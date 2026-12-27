"""Tests for task0001 (develop-once-option): SKILL.md's `--once` argument
handling, phase-boundary definition, stop condition 7, non-boundaries, and
the interactive closing line.

Covers task0001 Acceptance Criteria
(feature-docs/develop-once-option/tasks/task0001.md):

- AC-1 (FR1): 「引数処理」 gains a `--once` item stating (a) it ends the turn
  after exactly one phase, (b) it combines with `--batch`, (c) it is a
  per-invocation setting persisted neither to `workflow.yaml` nor to
  `phase-state/`; the frontmatter `argument-hint` includes `--once` and
  retains every pre-existing token.
- AC-2 (FR2, FR3, FR4, FR5): SKILL.md states all four phase-boundary kinds
  -- ordinary step, `retrospect`, verify-fail rework, automatic re-entry --
  each ending the turn once the corresponding state change is committed.
- AC-3 (FR6, NFR4): 「ターンを終わらせていい唯一の条件」 gains item 7 with
  items 1-6 unchanged (verbatim, byte-for-byte) and the closing anchor
  sentence still following the list.
- AC-4 (FR14): `--once` never ends the turn inside the implement phase; stop
  condition 5's wait turns and implement's launch/wake turns are stated as
  non-terminal.
- AC-5 (FR12): the interactive `--once` closing line matches SPEC.md FR12's
  wording exactly (whitespace-stripped, per this document's hard-wrap
  convention).
- AC-6 (NFR4, IMPLEMENTATION.md D3): the new content satisfies the D3
  placement invariants relevant to this task -- it sits before 「## 停止時の
  報告」, SKILL.md names no terminal-line `state` value literal anywhere,
  and the content this task added introduces no `gate_id` / "gate ID"
  mention.
- AC-7 (NFR2, NFR3): this module is discovered by
  `python3 -m unittest discover -s tests`, imports the Python standard
  library only, and every matcher added here carries a negative proof plus
  a non-vacuity guard.

This is a documentation-only task (Test Notes: unit-level structural
assertions over SKILL.md's raw text; no runtime behaviour changes, NFR2),
following the pattern established by tests/test_develop_skill_rewiring.py --
same target file, self-contained helpers, no cross-module import
(Cross-module isolation convention, IMPLEMENTATION.md Conventions).

Extended by batch-structured-result-output/task0003 (AC-6): the SKILL.md
state-literal absence guard is retargeted/widened from the narrower
`_restates_state_value_literal` (state-value shape only) to
`_find_sc5_literal_violations`, covering the full IMPLEMENTATION.md SC5
forbidden-literal set (the eight field-name tokens as a group, all fourteen
`reason` codes, the `no-step` sentinel, the removed SC6 prefix, and the
ordinary word "none" checked by `reason={value}` shape). The narrower
function and its existing forged-sample negative proof / false-positive
proof over ordinary step-status vocabulary are kept unchanged and reused by
the wider one.

Extended again by stop-reason-coverage/task0003: `SC5_REASON_CODES` gains
`no_work_required` (task-tier-reduction/task0004, previously missing from
this module's copy of the set) and `unmapped_stop`
(stop-reason-coverage/task0001), for fourteen total -- absence checks only,
matching this module's own cross-task-safety convention (D9-style: the
contract document defining these codes may not have merged into this
worktree yet).

Refreshed by develop-next-action-script/task0002 (FR12, SPEC A3): items 1, 2,
3, 4 and 7 of the stop list now say that next-action decides the condition and
name the result, so `ITEMS_1_TO_6_VERBATIM` and `ITEM_7_VERBATIM` are updated
in place to pin the new wording (items 5 and 6 are unchanged). The old wording
is kept as `PRE_NEXT_ACTION_ITEMS_1_TO_6_VERBATIM` /
`PRE_NEXT_ACTION_ITEM_7_VERBATIM`, the forged material of the negative proofs
of `_stop_list_problems` (AC-1). The boundary table gains a `--last-commit`
kind column, checked by `_boundary_table_problems` (AC-4).

Refreshed by review-cap-same-feature-rework/task0004 (FR1, FR2, FR3): the
stop list gains item 9 (the review rework-pending stop), so
`_stop_list_problems` expects items 1-9 and `ITEM_8_BASE_COMMIT` keeps item
8's own lines (the blank line that followed item 8 at the base commit now
follows item 9; item 8's lines are byte-identical). The boundary table gains
a fifth row, the `review-rework` kind, so the table matchers expect five rows
(`BOUNDARY_KIND_LABELS`, `BOUNDARY_ROW_LAST_COMMIT_KINDS`) and the helper
`_covers_all_phase_boundary_kinds` is renamed
`_covers_all_phase_boundary_kinds`. Test names are unchanged.

Refreshed by batch-result-doc-test-drift/task0001 (FR1, FR2): the stop list's
batch note no longer fixes stop point `wait`; it says the stop point is chosen
by the first-match rule of the SSOT's `## Result on a non-terminal turn`.
`ITEM_5_BATCH_NOTE` is re-pinned to the new note and the former fixed-`wait`
note is kept as `ITEM_5_BATCH_NOTE_FIXED_WAIT`, the text that must no longer
occur. Test names are unchanged.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

ARGUMENT_PROCESSING_HEADING = "## 引数処理"
STEP_0_HEADING = "## Step 0"
TURN_END_HEADING = "### ターンを終わらせていい唯一の条件"
TURN_END_ANCHOR = "これらに該当しない限り"
ONCE_SECTION_HEADING = "## `--once` のフェーズ境界"
STOP_REPORT_HEADING = "## 停止時の報告（停止条件 2-4 のみ）"
ONCE_BULLET_START_MARKER = "- `--once`:"
ONCE_BULLET_END_MARKER = "- パス引数"

BOUNDARY_TABLE_HEADER = '| 境界 | ターンが終わる条件 | 次の起動が再開する位置 |'
# review-cap-same-feature-rework/task0004: the fifth row, the consumption of the
# pending review rework, is appended.
BOUNDARY_KIND_LABELS = (
    "通常の step",
    "`retrospect`",
    "verify 失敗時の rework",
    "自動再エントリ",
    "review の rework 待ちの消費",
)

# IMPLEMENTATION.md D1's third terminal-line `state` value literal. Declared
# locally -- never imported from another module (Cross-module isolation,
# IMPLEMENTATION.md Conventions) -- and used for absence checks only. This
# module never asserts that any document DEFINES it; task0003 owns that.
PHASE_DONE_VALUE = "phase_done"
STATE_VALUE_DOMAIN = ("completed", "stopped", PHASE_DONE_VALUE)

# batch-structured-result-output/task0003 (IMPLEMENTATION.md SC5): this
# module's state-literal guard is retargeted from the narrower "third
# terminal-line state value" scope above to SC5's full forbidden-literal
# set -- declared locally, absence checks only, same cross-task/cross-
# module safety rationale as `tests/test_batch_stop_contract_skill_wiring.py`
# and `tests/test_batch_quiet_output_skill_wiring.py`'s identical (and
# independently-declared, never imported) copies of this same set.
SC5_PREFIX_LITERAL = "EM_WORKFLOW_TERMINAL:"
SC5_FIELD_NAME_TOKENS = (
    "`state`",
    "`step`",
    "`reason`",
    "`detail`",
    "`feature`",
    "`branch`",
    "`pr_url`",
    "`resume_conditions`",
)
SC5_REASON_CODES = (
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
    # Added by task-tier-reduction/task0004: the pre-run no-work stop.
    "no_work_required",
    "context_budget_reached",
    # Added by stop-reason-coverage/task0001: the catch-all fallback code
    # for every batch-terminating stop no other row names.
    "unmapped_stop",
)
SC5_SENTINEL_VALUE = "no-step"
# SC5's `reason` domain also includes the ordinary English word "none" --
# checked by the `reason={value}` shape only (same false-positive rationale
# as `state`), never as a bare word.
SC5_ORDINARY_REASON_VALUE = "none"

# The interactive `--once` closing line, SPEC.md FR12's exact wording
# (feature-docs/develop-once-option/SPEC.md).
CLOSING_LINE = '{step} が完了したよ。続きは /clear してから /em-workflow:develop {feature} を実行してね'

# The pre-existing wording of stop conditions 1-6, captured verbatim before
# this task's change (AC-3: item 7 is appended without altering a single
# character of the existing six).
#
# implement-failed-kind/task0003 (FR6) later extended item 3 with a second,
# explicitly-authorized pointer -- for the `implement` step's `failed`, stop
# condition 3's firing condition is narrowed by `failed_kind`, detailed in a
# new Step B block -- while leaving its pre-existing `needs_update`
# carve-out pointer untouched. That addition is reflected below so this
# constant keeps guarding what it always guarded: nothing else was inserted
# into or removed from the list, and item 7 still follows immediately.
#
# task-tier-reduction/task0005 (FR3) later rewrote item 1's wording so a
# `skipped` step is admitted whether it is design's own create-spec-decided
# skip or a tier's skip, instead of restricting the exception to design
# alone. Updated in place here (not duplicated) to pin the new wording --
# same convention tests/test_develop_skill_rewiring.py's module docstring
# already documents for this file's carve-out constant.
ITEMS_1_TO_6_VERBATIM = '1. `workflow` 配列の全 step が `completed`、ただし `skipped` の step が\n   あっても可（design 自身の判断による skip、または tier によるスキップの\n   いずれも該当。完了処理まで済ませた後）— next-action\n   （`scripts/next-action.py`。呼び方は Step B）が `step_c` を返したとき\n2. ある step を 2 回連続で実行しても status が進まない（= スタック。\n   next-action が `stop-condition-2` の停止を返したとき）\n3. ある step の status が `failed` / `needs_update`（= ユーザー介入が必要。\n   next-action が `stop-condition-3` の停止を返したとき。この条件の例外 —\n   自動再エントリのための `needs_update`、`implement` step の `failed` を\n   `failed_kind` で絞った自動再開、batch の verify の cap 到達 — も\n   next-action が判定する。詳細は Step B の「停止条件 3 との優先関係」と\n   「batch: implement の failed_kind による自動再開」参照）\n4. workflow.yaml の YAML parse エラー（= リカバリ不能。next-action が\n   `stop-condition-4` の停止を返したとき）\n5. implement フェーズでバックグラウンド implementer の完了通知を待つとき\n   （= キューループが定める正常な待機。次の 2 形がある:\n   (a) 起動/補充した直後、(b) failed 発生後のドレイン中 — 新規投入は\n   止めて in-flight の完了通知だけを待ち、全て回収してからユーザー三択を\n   出す（batch: 三択の代わりにタスクごと 1 回だけ自動 retry、2 回目の\n   failed で中断 — `batch-mode.md` の Non-packet gates 表、\n   `implement.failed-task`）。通知で起こされたら reconcile\n   → 補充（ドレイン中は補充しない）→\n   また待つ。queue_stop_guard hook が「空きスロットがあるのに補充せず\n   終える」ターンだけを exit 2 で弾き、failed 存在時はブロックしない）\n6. Step 0 の git-setup ゲートが中断を報告したとき\n   （gitleaks 不在 / git リポジトリでない / guard 失敗）\n'

ITEM_7_VERBATIM = '7. `--once` 指定時、1 フェーズが完了したとき（= next-action が境界の `stop`\n   を返したとき。フェーズ境界の定義は下記「`--once` のフェーズ境界」参照）'

# develop-next-action-script/task0002 (AC-1, AC-4): the stop list's items 1, 2,
# 3, 4 and 7 now say that next-action decides the condition and name the
# result; items 5, 6 and 8 stay byte-identical to the base commit. (The batch
# note after the list was byte-identical too until
# emit-batch-result-script/task0003 re-pinned it, see ITEM_5_BATCH_NOTE.)
#
# The pre-change wording of items 1-4 and 7 is kept under the PRE_ names: it
# is the forged material of the negative proofs below (the stop-list matcher
# must reject it). The constants above are refreshed in place by this feature
# to pin the new wording of items 1-4 and 7, with items 5 and 6 unchanged.
PRE_NEXT_ACTION_ITEMS_1_TO_6_VERBATIM = '1. `workflow` 配列の全 step が `completed`、ただし `skipped` の step が\n   あっても可（design 自身の判断による skip、または tier によるスキップの\n   いずれも該当。完了処理まで済ませた後）\n2. ある step を 2 回連続で実行しても status が進まない（= スタック）\n3. ある step の status が `failed` / `needs_update`（= ユーザー介入が必要。\n   ただし、フェーズプロトコルがそのフェーズの自動再エントリのために設定した\n   `needs_update` の間はこの条件では停止しない — 詳細は Step B の\n   「**停止条件 3 との優先関係**」参照。`implement` step の `failed` は\n   `failed_kind` により発火条件が絞られる — 詳細は Step B の\n   「**batch: implement の failed_kind による自動再開**」参照）\n4. workflow.yaml の YAML parse エラー（= リカバリ不能）\n5. implement フェーズでバックグラウンド implementer の完了通知を待つとき\n   （= キューループが定める正常な待機。次の 2 形がある:\n   (a) 起動/補充した直後、(b) failed 発生後のドレイン中 — 新規投入は\n   止めて in-flight の完了通知だけを待ち、全て回収してからユーザー三択を\n   出す（batch: 三択の代わりにタスクごと 1 回だけ自動 retry、2 回目の\n   failed で中断 — `batch-mode.md` の Non-packet gates 表、\n   `implement.failed-task`）。通知で起こされたら reconcile\n   → 補充（ドレイン中は補充しない）→\n   また待つ。queue_stop_guard hook が「空きスロットがあるのに補充せず\n   終える」ターンだけを exit 2 で弾き、failed 存在時はブロックしない）\n6. Step 0 の git-setup ゲートが中断を報告したとき\n   （gitleaks 不在 / git リポジトリでない / guard 失敗）\n'
PRE_NEXT_ACTION_ITEM_7_VERBATIM = '7. `--once` 指定時、1 フェーズが完了したとき（フェーズ境界の定義は下記\n   「`--once` のフェーズ境界」参照）'

# Base-commit bytes of the pieces that must not change (each item keeps its own
# lines and the blank line that follows it when one follows).
ITEM_5_BASE_COMMIT = '5. implement フェーズでバックグラウンド implementer の完了通知を待つとき\n   （= キューループが定める正常な待機。次の 2 形がある:\n   (a) 起動/補充した直後、(b) failed 発生後のドレイン中 — 新規投入は\n   止めて in-flight の完了通知だけを待ち、全て回収してからユーザー三択を\n   出す（batch: 三択の代わりにタスクごと 1 回だけ自動 retry、2 回目の\n   failed で中断 — `batch-mode.md` の Non-packet gates 表、\n   `implement.failed-task`）。通知で起こされたら reconcile\n   → 補充（ドレイン中は補充しない）→\n   また待つ。queue_stop_guard hook が「空きスロットがあるのに補充せず\n   終える」ターンだけを exit 2 で弾き、failed 存在時はブロックしない）\n'
ITEM_6_BASE_COMMIT = '6. Step 0 の git-setup ゲートが中断を報告したとき\n   （gitleaks 不在 / git リポジトリでない / guard 失敗）\n'
# review-cap-same-feature-rework/task0004: item 8 keeps its own lines; item 9 now
# follows it directly, so the blank line that followed item 8 at the base commit
# is no longer part of item 8.
ITEM_8_BASE_COMMIT = '8. Step A の事前見積りが「対応すべき作業が無い」と判定し、ワークフローを\n   開始せず停止するとき（stop point `no-work-required`。判定手順は\n   Step A 参照）\n'
ITEM_5_BATCH_NOTE_BASE_COMMIT = 'batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\nメッセージとして `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md`\nの `## Result on a non-terminal turn` が定める結果のみを出す（implement の\nlaunch / wake ターンについては下記「`--once` のフェーズ境界」の非境界の\nnote も参照）。\n\n'
# emit-batch-result-script/task0003 (FR6): the batch note after the stop list
# said that stop condition 5's wait turn ends with only the output of
# `emit-batch-result.py` (stop point `wait`), instead of citing the SSOT's
# non-terminal result. The base-commit text above stays as the forged
# material of the negative proofs: the new pin must reject it.
#
# batch-result-doc-test-drift/task0001 (FR1, FR2): that note fixed the stop
# point to `wait`, which restated what the SSOT's first-match rule decides. It
# is kept here as ITEM_5_BATCH_NOTE_FIXED_WAIT, the text that must no longer
# occur in SKILL.md, and ITEM_5_BATCH_NOTE is re-pinned to the note that leaves
# the choice of stop point to the first-match rule of the SSOT's
# `## Result on a non-terminal turn`.
ITEM_5_BATCH_NOTE_FIXED_WAIT = 'batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\nメッセージを `emit-batch-result.py` の出力のみとする（stop point `wait`。\n下記「バッチ構造化結果」参照。implement の launch / wake ターンについては\n下記「`--once` のフェーズ境界」の非境界の note も参照）。\n\n'
ITEM_5_BATCH_NOTE = 'batch: 停止条件 5 の待機ターンは、(a)(b) いずれの形でも最後の assistant\nメッセージを `emit-batch-result.py` の出力のみとする（stop point は\n`${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n`## Result on a non-terminal turn` の first-match 規則で選ぶ。下記\n「バッチ構造化結果」参照。implement の launch / wake ターンについては\n下記「`--once` のフェーズ境界」の非境界の note も参照）。\n\n'
BATCH_NOTE_SSOT_PATH = "${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md"
BATCH_NOTE_SSOT_SECTION = "## Result on a non-terminal turn"
BYTE_IDENTICAL_STOP_LIST_ITEMS = {
    5: ITEM_5_BASE_COMMIT,
    6: ITEM_6_BASE_COMMIT,
    8: ITEM_8_BASE_COMMIT,
}

NATURAL_LANGUAGE_SENTENCE = "サブエージェントやフェーズプロトコルの自然言語出力を判断材料にしない"

# Items that say next-action decides the condition, with the result each names
# (IMPLEMENTATION.md C2: step_c, stop-condition-2/3/4; item 7 is the --once
# boundary stop). Item 3 also says that its exceptions are next-action's.
NEXT_ACTION_ITEM_NEEDLES = {
    1: ("`step_c`",),
    2: ("`stop-condition-2`",),
    3: ("`stop-condition-3`", "例外"),
    4: ("`stop-condition-4`",),
    7: ("`--once`", "境界"),
    # review-cap-same-feature-rework/task0004: item 9 names next-action, the
    # kind it is decided from, and the two blocks it cites.
    9: ("`review-rework-pending`", "Rework-pending stop", "Pending review rework"),
}
STOP_LIST_END_HEADING = "### してはならないこと"

# AC-4: the `--last-commit` kinds of the boundary table (IMPLEMENTATION.md C1;
# review-cap-same-feature-rework SC7 adds the fifth), one per row, in table order.
BOUNDARY_ROW_LAST_COMMIT_KINDS = (
    ("通常の step", "step-completed"),
    ("`retrospect`", "retrospect-completed"),
    ("verify 失敗時の rework", "verify-rework"),
    ("自動再エントリ", "auto-reentry"),
    ("review の rework 待ちの消費", "review-rework"),
)
BOUNDARY_TABLE_KIND_COLUMN = "`--last-commit` の KIND"

# repo-suite-pinned-test-drift/task0002: SKILL.md's `--pr` item was added by
# a prior feature (batch-pr-option), gaining a `--pr` token on this line that
# this module's pin had not followed. Updated to the current line 4,
# character for character.
ARGUMENT_HINT_LINE = 'argument-hint: "[feature-path] [--report-only] [--batch] [--once] [--pr] [task-description]"'

# The tokens the argument-hint line must retain. Kept as a matcher (below)
# rather than an inline loop, so the check carries a negative proof
# (IMPLEMENTATION.md Conventions: matcher / loader separation, NFR3).
ARGUMENT_HINT_REQUIRED_TOKENS = (
    "feature-path",
    "--report-only",
    "--batch",
    "--once",
    "--pr",
    "task-description",
)


def _argument_hint_line_has_required_tokens(line):
    """FR1 / NFR3 matcher: true iff `line` contains every token the
    argument-hint line must retain, `--pr` included alongside every token
    required before it."""
    return all(token in line for token in ARGUMENT_HINT_REQUIRED_TOKENS)


def _read(path):
    if not path.is_file():
        raise AssertionError(f"expected file to exist: {path}")
    return path.read_text(encoding="utf-8")


def _section(text, start_marker, end_marker):
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _strip_ws(text):
    # Strip ALL whitespace (not collapse to one space): this document
    # hard-wraps Japanese prose without a space at the break point, so
    # collapsing to a single space would inject whitespace the source never
    # had and break substring matches that span a wrap (same rationale as
    # tests/test_develop_skill_rewiring.py's helper of the same name).
    return re.sub(r"\s+", "", text)


def _extract_boundary_rows(text):
    """Returns the data rows of the phase-boundary table (each a raw
    ``| ... | ... | ... |`` line), skipping the header and separator rows.
    Empty list if the table header is absent."""
    if BOUNDARY_TABLE_HEADER not in text:
        return []
    rest = text[text.index(BOUNDARY_TABLE_HEADER):]
    lines = rest.splitlines()
    rows = []
    for line in lines[2:]:
        if not line.startswith("|"):
            break
        rows.append(line)
    return rows


def _covers_all_phase_boundary_kinds(text):
    """AC-2's matcher: true iff `text` contains the phase-boundary table
    with exactly the five expected kinds, in order, and each row states
    that the boundary is reached once the corresponding change is
    committed (「コミット済み」). (Four kinds before
    review-cap-same-feature-rework/task0004 added the fifth.)"""
    rows = _extract_boundary_rows(text)
    if len(rows) != len(BOUNDARY_KIND_LABELS):
        return False
    for label, row in zip(BOUNDARY_KIND_LABELS, rows):
        if label not in row:
            return False
        if "コミット済み" not in row:
            return False
    return True


def _restates_state_value_literal(text):
    """AC-6 / IMPLEMENTATION.md D3-5 matcher: true iff `text` names a
    terminal-line `state` value -- either the contract shape
    ``state={value}`` (bare, backticked or double-quoted) for any member of
    the domain, or the bare `--once`-boundary value on its own (D2 rule 2:
    it is contract-only vocabulary that occurs nowhere else, so a bare
    check adds no false-positive surface)."""
    for value in STATE_VALUE_DOMAIN:
        for shape in (f"state={value}", f"`state={value}`", f'"state={value}"'):
            if shape in text:
                return True
    if PHASE_DONE_VALUE in text:
        return True
    return False


def _find_sc5_literal_violations(text):
    """AC-6 (task0003, IMPLEMENTATION.md SC5): returns a list of human-
    readable violation descriptions if `text` restates any SC5 forbidden
    literal, empty when none is restated. Widens this module's state-value-
    only guard above to the full SC5 set (SC1's eight field-name tokens,
    checked as a GROUP for the same false-positive reason as the four-field
    predecessor in the sibling wiring modules; every `reason` code
    including the twelfth, `context_budget_reached`; the `no-step`
    sentinel; the removed SC6 prefix; and the ordinary word "none", checked
    by `reason={value}` shape only since it is common English prose)."""
    violations = []
    if SC5_PREFIX_LITERAL in text:
        violations.append(f"prefix literal {SC5_PREFIX_LITERAL!r} restated")
    if all(token in text for token in SC5_FIELD_NAME_TOKENS):
        violations.append("all eight field-name tokens restated together")
    for code in SC5_REASON_CODES:
        if code in text:
            violations.append(f"reason code {code!r} restated")
    if SC5_SENTINEL_VALUE in text:
        violations.append(f"sentinel value {SC5_SENTINEL_VALUE!r} restated")
    if _restates_state_value_literal(text):
        violations.append("state-value shape restated")
    reason_none_shape = f"reason={SC5_ORDINARY_REASON_VALUE}"
    if reason_none_shape in text:
        violations.append(f"reason-value shape {reason_none_shape!r} restated")
    return violations


class TestArgumentProcessingOnceOption(unittest.TestCase):
    """AC-1: 「引数処理」 documents `--once` as per-invocation, combinable
    with `--batch`, and persisted nowhere; the frontmatter `argument-hint`
    includes it alongside every pre-existing token."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(
            cls.text, ARGUMENT_PROCESSING_HEADING, STEP_0_HEADING
        )

    def test_once_bullet_present(self):
        self.assertIn("`--once`:", self.section)

    def test_ends_turn_after_one_phase(self):
        self.assertIn(
            _strip_ws("指定時は 1 フェーズを実行してターンを終える"),
            _strip_ws(self.section),
        )

    def test_combinable_with_batch(self):
        self.assertIn("`--batch` と併用できる", self.section)

    def test_not_persisted_to_workflow_yaml_or_phase_state(self):
        self.assertIn(
            _strip_ws("`workflow.yaml` にも `phase-state/` にも一切記録しない"),
            _strip_ws(self.section),
        )

    def test_argument_hint_line_includes_once_and_retains_existing_tokens(self):
        self.assertIn(ARGUMENT_HINT_LINE, self.text)
        self.assertTrue(
            _argument_hint_line_has_required_tokens(ARGUMENT_HINT_LINE),
            "expected the argument-hint line to retain every required "
            "token, --pr included",
        )


class TestArgumentHintTokenMatcherCanFail(unittest.TestCase):
    """AC-4 / NFR3: negative proof plus non-vacuity guard for
    `_argument_hint_line_has_required_tokens` -- a forged argument-hint line
    equal to the current one but without `--pr`."""

    FORGED_LINE_WITHOUT_PR = (
        'argument-hint: "[feature-path] [--report-only] [--batch] '
        '[--once] [task-description]"'
    )

    def test_forged_line_is_well_formed_and_missing_pr(self):
        # Non-vacuity guard: the forged line genuinely lacks `--pr` while
        # retaining every other required token, so the rejection below
        # exercises the token check, not a fixture defect.
        self.assertNotIn("--pr", self.FORGED_LINE_WITHOUT_PR)
        for token in (
            "feature-path",
            "--report-only",
            "--batch",
            "--once",
            "task-description",
        ):
            self.assertIn(token, self.FORGED_LINE_WITHOUT_PR)

    def test_matcher_rejects_line_missing_pr(self):
        self.assertFalse(
            _argument_hint_line_has_required_tokens(self.FORGED_LINE_WITHOUT_PR),
            "matcher failed to detect the missing --pr token",
        )


class TestStopCondition7AppendedWithoutAlteringExisting(unittest.TestCase):
    """AC-3: item 7 is appended, items 1-6 keep their current wording
    verbatim, and the closing anchor sentence still follows the list."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.turn_end_section = _section(
            cls.text, TURN_END_HEADING, TURN_END_ANCHOR
        )

    def test_items_1_to_6_immediately_followed_by_item_7_unchanged(self):
        # A single substring check proves three things at once: items 1-6
        # are present byte-for-byte as captured before this task's change,
        # item 7 immediately follows with nothing inserted between them,
        # and nothing was appended after item 6 elsewhere in the list.
        self.assertIn(
            ITEMS_1_TO_6_VERBATIM + ITEM_7_VERBATIM, self.turn_end_section
        )

    def test_item_7_mentions_once(self):
        self.assertIn("`--once`", ITEM_7_VERBATIM)

    def test_anchor_sentence_follows_item_7(self):
        item_7_idx = self.text.index("7. `--once`")
        anchor_idx = self.text.index(TURN_END_ANCHOR, item_7_idx)
        self.assertGreater(anchor_idx, item_7_idx)


class TestOnceSectionCoversAllFourPhaseBoundaryKinds(unittest.TestCase):
    """AC-2: SKILL.md states all phase-boundary kinds (four, and the fifth
    added by review-cap-same-feature-rework/task0004), each reached once the
    corresponding change is committed."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(
            cls.text, ONCE_SECTION_HEADING, STOP_REPORT_HEADING
        )

    def test_blanket_committed_sentence_present(self):
        self.assertIn(
            _strip_ws("コミット済みになった時点で"), _strip_ws(self.section)
        )

    def test_covers_all_four_phase_boundary_kinds(self):
        self.assertTrue(
            _covers_all_phase_boundary_kinds(self.section),
            "expected the phase-boundary table to state exactly the five "
            "kinds, each committed",
        )

    def test_ordinary_step_boundary_names_design_skipped_exception(self):
        # task-tier-reduction/task0005 (FR3): rewritten so the ordinary-step
        # boundary row admits `skipped` regardless of whether design's own
        # skip or a tier's skip caused it, instead of restricting the
        # exception to design alone -- updated in place (not duplicated),
        # same convention as the ITEMS_1_TO_6_VERBATIM update above.
        self.assertIn("`skipped`", self.section)
        self.assertIn("design 自身の skip", self.section)
        self.assertIn("tier による skip", self.section)

    def test_retrospect_boundary_defers_step_c_to_next_launch(self):
        self.assertIn(
            _strip_ws("StepC（完了処理）はここでは実行せず"),
            _strip_ws(self.section),
        )

    def test_verify_fail_rework_boundary_names_implement_and_verify_pending(self):
        self.assertIn(
            "`implement`、`review`、`verify` を `pending` に戻し", self.section
        )

    def test_automatic_reentry_boundary_names_both_transitions(self):
        self.assertIn("`create-plan` → `needs_update`", self.section)
        self.assertIn("`create-spec` → `needs_update`", self.section)


class TestPhaseBoundaryMatcherCanFail(unittest.TestCase):
    """AC-2 / NFR3: negative proof plus non-vacuity guard for
    `_covers_all_phase_boundary_kinds` -- a forged section stating
    only three of the boundary kinds (omitting automatic re-entry)."""

    FORGED_THREE_KIND_TEXT = (
        "...\n\n"
        f"{ONCE_SECTION_HEADING}\n\n"
        "`--once` 指定時にターンを終える境界は次の 3 種。\n\n"
        f"{BOUNDARY_TABLE_HEADER}\n"
        "|---|---|---|\n"
        "| 通常の step | ...コミット済み | 次の step |\n"
        "| `retrospect` | ...コミット済み | Step C（完了処理） |\n"
        "| verify 失敗時の rework | ...コミット済み | `implement` |\n"
        "\n"
        f"{STOP_REPORT_HEADING}\n"
    )

    def test_forged_three_kind_table_is_well_formed_and_found(self):
        # Non-vacuity guard: the slicer finds the section, it genuinely has
        # exactly three data rows, and each of the three names its expected
        # boundary kind -- so the rejection below exercises the count/kind
        # comparison, not a slicing or fixture defect.
        section = _section(
            self.FORGED_THREE_KIND_TEXT, ONCE_SECTION_HEADING, STOP_REPORT_HEADING
        )
        rows = _extract_boundary_rows(section)
        self.assertEqual(len(rows), 3)
        self.assertIn("通常の step", section)
        self.assertIn("`retrospect`", section)
        self.assertIn("verify 失敗時の rework", section)
        self.assertNotIn("自動再エントリ", section)

    def test_matcher_rejects_the_three_kind_forgery(self):
        section = _section(
            self.FORGED_THREE_KIND_TEXT, ONCE_SECTION_HEADING, STOP_REPORT_HEADING
        )
        self.assertFalse(
            _covers_all_phase_boundary_kinds(section),
            "matcher failed to detect the missing automatic-re-entry "
            "boundary kind",
        )


class TestNonBoundariesStated(unittest.TestCase):
    """AC-4 (FR14): `--once` never ends the turn inside the implement
    phase; stop condition 5's wait turns and implement's launch/wake turns
    are stated as non-terminal."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(
            cls.text, ONCE_SECTION_HEADING, STOP_REPORT_HEADING
        )

    def test_no_mid_implement_termination(self):
        self.assertIn(
            _strip_ws("implementフェーズの途中ではターンを終えない"),
            _strip_ws(self.section),
        )
        self.assertIn(
            _strip_ws("in-flightの実装者がプロセス終了で失われるため"),
            _strip_ws(self.section),
        )

    def test_stop_condition_5_wait_turn_is_non_terminal(self):
        self.assertIn("停止条件 5", self.section)

    def test_implement_launch_and_wake_turns_are_non_terminal(self):
        self.assertIn(
            _strip_ws("launch / wakeターンは非終端"), _strip_ws(self.section)
        )


class TestInteractiveClosingLineMatchesSpecFR12(unittest.TestCase):
    """AC-5: the interactive `--once` closing line matches SPEC.md FR12's
    wording exactly, whitespace-stripped."""

    def test_closing_line_present_verbatim(self):
        text = _read(SKILL_PATH)
        self.assertIn(_strip_ws(CLOSING_LINE), _strip_ws(text))

    def test_closing_line_carries_both_placeholders(self):
        self.assertIn("{step}", CLOSING_LINE)
        self.assertIn("{feature}", CLOSING_LINE)


class TestPlacementInvariantsD3(unittest.TestCase):
    """AC-6 (IMPLEMENTATION.md D3): the new content sits before 「## 停止時の
    報告」, SKILL.md names no terminal-line `state` value literal anywhere,
    and the content this task added introduces no `gate_id` mention."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.once_section = _section(
            cls.text, ONCE_SECTION_HEADING, STOP_REPORT_HEADING
        )
        arg_section = _section(
            cls.text, ARGUMENT_PROCESSING_HEADING, STEP_0_HEADING
        )
        cls.once_bullet = _section(
            arg_section, ONCE_BULLET_START_MARKER, ONCE_BULLET_END_MARKER
        )

    def test_once_section_precedes_stop_report_heading(self):
        once_idx = self.text.index(ONCE_SECTION_HEADING)
        stop_report_idx = self.text.index(STOP_REPORT_HEADING)
        self.assertLess(once_idx, stop_report_idx)

    def test_no_state_value_literal_anywhere_in_skill_md(self):
        self.assertFalse(
            _restates_state_value_literal(self.text),
            "SKILL.md must name no terminal-line `state` value literal "
            "anywhere (D3-5); the state is described by role, the value "
            "is left to the SSOT",
        )

    def test_new_content_introduces_no_gate_id_mention(self):
        new_content = self.once_section + self.once_bullet + ITEM_7_VERBATIM
        self.assertNotIn("gate_id", new_content)
        self.assertNotIn("gate ID", new_content)

    def test_no_sc5_literal_anywhere_in_skill_md(self):
        # batch-structured-result-output/task0003 (AC-6): the state-literal
        # guard above is retargeted/widened to IMPLEMENTATION.md's full SC5
        # forbidden-literal set.
        self.assertEqual(
            _find_sc5_literal_violations(self.text),
            [],
            "SKILL.md must restate no SC5 member anywhere",
        )


class TestStateValueLiteralMatcherCanFail(unittest.TestCase):
    """AC-6 / NFR3: negative proof plus non-vacuity guard for
    `_restates_state_value_literal` -- a forged excerpt that restates the
    `--once` boundary's `state` value in the contract shape."""

    FORGED_STATE_LITERAL_TEXT = (
        "`--once` が終わるとターンは `state=phase_done` になる。"
    )

    def test_forged_text_is_well_formed_and_contains_the_literal(self):
        # Non-vacuity guard: the forged excerpt genuinely carries the
        # contract-shaped literal, so the rejection below exercises the
        # comparison, not a fixture defect.
        self.assertIn(PHASE_DONE_VALUE, self.FORGED_STATE_LITERAL_TEXT)
        self.assertIn("state=", self.FORGED_STATE_LITERAL_TEXT)

    def test_matcher_rejects_the_forged_state_literal(self):
        self.assertTrue(
            _restates_state_value_literal(self.FORGED_STATE_LITERAL_TEXT),
            "matcher failed to detect the forged state-value restatement",
        )

    def test_matcher_passes_ordinary_step_status_prose(self):
        # False-positive guard: bare `completed` / `stopped` as ordinary
        # workflow.yaml step-status vocabulary must not be flagged -- the
        # real SKILL.md uses `completed` extensively for step statuses.
        ordinary_prose = "step の `status` が `completed` になり、コミット済み"
        self.assertFalse(_restates_state_value_literal(ordinary_prose))


class TestSc5LiteralMatcherCanFail(unittest.TestCase):
    """AC-6 (task0003): negative proof plus non-vacuity guard for
    `_find_sc5_literal_violations` -- forged excerpts each restating one
    dimension SC5 adds beyond the state-value shape already covered above
    (the eight-field group, a reason code, the sentinel, the prefix, and
    the `reason=none` shape)."""

    FORGED_FIELD_GROUP_TEXT = (
        "構造化結果は `state` / `step` / `reason` / `detail` / `feature` / "
        "`branch` / `pr_url` / `resume_conditions` の 8 キーを持つ。"
    )
    FORGED_REASON_CODE_TEXT = "reason は step_stuck を含む。"
    FORGED_SENTINEL_TEXT = "step が no-step のとき。"
    FORGED_PREFIX_TEXT = "行は EM_WORKFLOW_TERMINAL: で始まる。"
    FORGED_REASON_NONE_TEXT = "通常完了では reason=none。"

    def test_forged_samples_are_well_formed(self):
        # Non-vacuity guard: each forged sample genuinely carries the
        # literal it targets.
        self.assertTrue(
            all(t in self.FORGED_FIELD_GROUP_TEXT for t in SC5_FIELD_NAME_TOKENS)
        )
        self.assertIn("step_stuck", self.FORGED_REASON_CODE_TEXT)
        self.assertIn("no-step", self.FORGED_SENTINEL_TEXT)
        self.assertIn(SC5_PREFIX_LITERAL, self.FORGED_PREFIX_TEXT)
        self.assertIn("reason=none", self.FORGED_REASON_NONE_TEXT)

    def test_matcher_rejects_each_forged_dimension(self):
        for sample in (
            self.FORGED_FIELD_GROUP_TEXT,
            self.FORGED_REASON_CODE_TEXT,
            self.FORGED_SENTINEL_TEXT,
            self.FORGED_PREFIX_TEXT,
            self.FORGED_REASON_NONE_TEXT,
        ):
            self.assertTrue(
                _find_sc5_literal_violations(sample),
                f"matcher failed to detect a violation in {sample!r}",
            )

    def test_matcher_passes_ordinary_prose_including_the_word_none(self):
        # False-positive guard: "none" as ordinary prose (never in the
        # `reason=none` shape) must not be flagged.
        ordinary_prose = (
            "None of the gates below carries a marker; the step completed, "
            "another was skipped, and the run stopped cleanly afterward."
        )
        self.assertEqual(_find_sc5_literal_violations(ordinary_prose), [])


class TestSc5ReasonCodesIncludesLatestCodes(unittest.TestCase):
    """AC-4 (stop-reason-coverage/task0003): `SC5_REASON_CODES` -- the
    absence-only forbidden-literal set `_find_sc5_literal_violations`
    checks against -- includes `no_work_required` (task-tier-reduction/
    task0004: the pre-run no-work stop) and `unmapped_stop`
    (stop-reason-coverage/task0001: the catch-all fallback code for every
    batch-terminating stop no other row names), so the absence guard above
    (`test_no_sc5_literal_anywhere_in_skill_md`) now covers both. This tuple
    is never asserted against the contract document itself (cross-task
    worktree-independence, matching this module's own D9-style convention
    for absence-only literal sets)."""

    def test_includes_no_work_required(self):
        self.assertIn("no_work_required", SC5_REASON_CODES)

    def test_includes_unmapped_stop(self):
        self.assertIn("unmapped_stop", SC5_REASON_CODES)

    def test_reason_codes_have_no_duplicates(self):
        self.assertEqual(len(SC5_REASON_CODES), len(set(SC5_REASON_CODES)))


# === develop-next-action-script/task0002 ===================================


def _stop_list_items(section):
    """Numbered items of the stop list as an ordered list of
    (number, raw_text). raw_text keeps the item's own lines and the blank
    line that follows it when one follows, so a byte-identity comparison is
    possible. A line that is neither numbered, indented nor blank ends the
    current item (the batch note that follows item 8 is not part of it)."""
    items = []
    current = None
    for line in section.splitlines(keepends=True):
        head = re.match(r"(\d+)\. ", line)
        if head:
            current = [int(head.group(1)), line]
            items.append(current)
        elif current is not None and (line.startswith("   ") or line.strip() == ""):
            current[1] += line
        else:
            current = None
    return [(number, raw) for number, raw in items]


def _stop_list_problems(section):
    """AC-1 matcher: returns human-readable problems, empty when the stop
    list keeps items 1-9 in order, items 1, 2, 3, 4, 7 and 9 each say that
    next-action decides the condition and name the corresponding result, and
    items 5, 6 and 8 are byte-identical to the base commit (item 9 is added
    by review-cap-same-feature-rework/task0004)."""
    problems = []
    items = _stop_list_items(section)
    numbers = [number for number, _ in items]
    if numbers != list(range(1, 10)):
        return [f"items are numbered {numbers}, expected 1-9 in order"]
    by_number = dict(items)
    for number, needles in NEXT_ACTION_ITEM_NEEDLES.items():
        text = by_number[number]
        if "next-action" not in text:
            problems.append(f"item {number} does not say that next-action decides it")
        for needle in needles:
            if needle not in text:
                problems.append(f"item {number} does not name {needle}")
    for number, base in BYTE_IDENTICAL_STOP_LIST_ITEMS.items():
        if by_number[number] != base:
            problems.append(f"item {number} differs from the base commit")
    return problems


def _boundary_table_problems(text):
    """AC-4 matcher: returns problems, empty when the boundary table has a
    `--last-commit` kind column and each of its rows names its kind."""
    if BOUNDARY_TABLE_HEADER not in text:
        return ["boundary table header is absent"]
    header = text[text.index(BOUNDARY_TABLE_HEADER):].splitlines()[0]
    problems = []
    if BOUNDARY_TABLE_KIND_COLUMN not in header:
        problems.append("the table header has no `--last-commit` kind column")
    rows = _extract_boundary_rows(text)
    if len(rows) != len(BOUNDARY_ROW_LAST_COMMIT_KINDS):
        return problems + [
            f"the table has {len(rows)} rows, expected {len(BOUNDARY_ROW_LAST_COMMIT_KINDS)}"
        ]
    for (label, kind), row in zip(BOUNDARY_ROW_LAST_COMMIT_KINDS, rows):
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if label not in cells[0]:
            problems.append(f"row {label!r} is out of order or missing")
        if cells[-1] != f"`{kind}`":
            problems.append(f"row {label!r} does not end with the kind `{kind}`")
    return problems


def _once_section_ends_turn_on_boundary_stop(section):
    """AC-4 matcher: the sentence deciding the turn end says the turn ends
    when next-action returns the boundary stop (a stop whose `stop_point` is
    null)."""
    stripped = _strip_ws(section)
    return (
        "next-action" in section
        and _strip_ws("境界の `stop`") in stripped
        and _strip_ws("`stop_point` が null") in stripped
    )


class TestStopListNamesNextActionResults(unittest.TestCase):
    """AC-1 (FR12; SPEC A3): the stop list keeps its heading and items 1-8 in
    order; items 1, 2, 3, 4 and 7 say that next-action decides them and name
    the result; items 5, 6 and 8 are byte-identical to the base commit; the
    item-5 batch note is re-pinned (emit-batch-result-script/task0003: it says
    the wait turn ends with only the output of emit-batch-result.py;
    batch-result-doc-test-drift/task0001: it leaves the choice of stop point
    to the SSOT's first-match rule instead of fixing stop point `wait`); the
    natural-language sentence stays."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, TURN_END_HEADING, TURN_END_ANCHOR)

    def test_items_1_to_8_in_order_with_next_action_results(self):
        # review-cap-same-feature-rework/task0004: the list now has items 1-9;
        # the name is kept, the matcher expects item 9 as well.
        self.assertEqual(_stop_list_problems(self.section), [])

    def test_batch_note_follows_item_8_unchanged(self):
        # Name kept so recorded test IDs stay valid.
        # review-cap-same-feature-rework/task0004: item 8 keeps its own lines,
        # item 9 follows it directly, and the batch note follows item 9.
        # Since emit-batch-result-script/task0003 the note is the re-pinned
        # note (ITEM_5_BATCH_NOTE), not the base-commit text.
        self.assertIn(ITEM_8_BASE_COMMIT + "9. ", self.text)
        self.assertIn(ITEM_5_BATCH_NOTE, self.text)
        item_9 = dict(_stop_list_items(self.section))[9]
        self.assertIn(item_9 + ITEM_5_BATCH_NOTE, self.text)

    def test_base_commit_batch_note_is_replaced_by_the_script_note(self):
        # emit-batch-result-script/task0003 (AC-4): the note citing the SSOT's
        # non-terminal result is gone; its replacement opens with the same
        # pinned phrase and keeps both wait forms and the pointer to the
        # non-boundary note.
        # batch-result-doc-test-drift/task0001 (AC-3): the replacement no
        # longer fixes stop point `wait`; it delegates the choice of stop
        # point to the first-match rule of the SSOT's
        # `## Result on a non-terminal turn`, citing the SSOT path and that
        # heading, and the fixed-`wait` note text no longer occurs in SKILL.md.
        self.assertNotIn(ITEM_5_BATCH_NOTE_BASE_COMMIT, self.text)
        self.assertNotIn(ITEM_5_BATCH_NOTE_FIXED_WAIT, self.text)
        self.assertTrue(ITEM_5_BATCH_NOTE.startswith("batch: 停止条件 5 の待機ターンは"))
        self.assertTrue(ITEM_5_BATCH_NOTE_BASE_COMMIT.startswith("batch: 停止条件 5 の待機ターンは"))
        self.assertTrue(ITEM_5_BATCH_NOTE_FIXED_WAIT.startswith("batch: 停止条件 5 の待機ターンは"))
        self.assertIn("(a)(b)", ITEM_5_BATCH_NOTE)
        self.assertIn("非境界の note も参照", ITEM_5_BATCH_NOTE)
        stripped = _strip_ws(ITEM_5_BATCH_NOTE)
        self.assertIn("first-match", ITEM_5_BATCH_NOTE)
        self.assertIn(_strip_ws(BATCH_NOTE_SSOT_PATH), stripped)
        self.assertIn(_strip_ws(BATCH_NOTE_SSOT_SECTION), stripped)
        self.assertNotIn(_strip_ws("stop point `wait`"), stripped)
        # The pinned constant is the live note: the delegation is in SKILL.md.
        self.assertIn(ITEM_5_BATCH_NOTE, self.text)

    def test_fixed_wait_note_is_a_well_formed_forgery_of_the_live_note(self):
        # Non-vacuity guard for the absence check above: the fixed-`wait` text
        # is real wording (it carries the pinned opening, both forms, the
        # script output, exclusivity and the pointer), differs from the live
        # note only in the stop point clause, and is not a substring of it.
        self.assertIn("(a)(b)", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertIn("`emit-batch-result.py` の出力のみとする", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertIn("非境界の note も参照", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertIn("stop point `wait`", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertNotIn("batch-terminal-line.md", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertNotIn("first-match", ITEM_5_BATCH_NOTE_FIXED_WAIT)
        self.assertNotIn(ITEM_5_BATCH_NOTE_FIXED_WAIT, ITEM_5_BATCH_NOTE)
        self.assertNotEqual(ITEM_5_BATCH_NOTE_FIXED_WAIT, ITEM_5_BATCH_NOTE)

    def test_closing_paragraph_keeps_the_natural_language_sentence(self):
        closing = _section(self.text, TURN_END_ANCHOR, STOP_LIST_END_HEADING)
        self.assertIn(_strip_ws(NATURAL_LANGUAGE_SENTENCE), _strip_ws(closing))

    def test_closing_paragraph_says_next_action_is_called_after_each_phase(self):
        closing = _section(self.text, TURN_END_ANCHOR, STOP_LIST_END_HEADING)
        self.assertIn("next-action", closing)
        self.assertIn(_strip_ws("フェーズ完了のたびに"), _strip_ws(closing))


class TestStopListMatcherCanFail(unittest.TestCase):
    """AC-1 / NFR3: negative proofs and non-vacuity guards for
    `_stop_list_problems`."""

    @classmethod
    def setUpClass(cls):
        cls.live = _section(_read(SKILL_PATH), TURN_END_HEADING, TURN_END_ANCHOR)
        # review-cap-same-feature-rework/task0004: the pre-change list of items
        # 1-8 (before develop-next-action-script/task0002), alone and with a
        # stand-in item 9 that names nothing, so the matcher gets past the
        # numbering check and the per-item rejections are exercised.
        cls.pre_change_items_1_to_8 = (
            f"{TURN_END_HEADING}\n\n"
            + PRE_NEXT_ACTION_ITEMS_1_TO_6_VERBATIM
            + PRE_NEXT_ACTION_ITEM_7_VERBATIM
            + "\n"
            + ITEM_8_BASE_COMMIT
            + "\n"
            + ITEM_5_BATCH_NOTE_BASE_COMMIT
        )
        cls.pre_change = (
            f"{TURN_END_HEADING}\n\n"
            + PRE_NEXT_ACTION_ITEMS_1_TO_6_VERBATIM
            + PRE_NEXT_ACTION_ITEM_7_VERBATIM
            + "\n"
            + ITEM_8_BASE_COMMIT
            + "9. 別の条件\n\n"
            + ITEM_5_BATCH_NOTE_BASE_COMMIT
        )

    def test_forged_pre_change_list_is_well_formed_and_parses_to_items_1_to_8(self):
        # Non-vacuity guard: the forged list carries all eight numbered items
        # (and, with the stand-in item 9, nine), so the rejection below is
        # attributable to the missing next-action statements, not to a
        # parsing defect.
        numbers = [number for number, _ in _stop_list_items(self.pre_change_items_1_to_8)]
        self.assertEqual(numbers, list(range(1, 9)))
        self.assertNotIn("next-action", self.pre_change_items_1_to_8)
        numbers = [number for number, _ in _stop_list_items(self.pre_change)]
        self.assertEqual(numbers, list(range(1, 10)))
        self.assertNotIn("next-action", self.pre_change)

    def test_matcher_rejects_the_eight_item_list_by_its_numbering(self):
        self.assertEqual(
            _stop_list_problems(self.pre_change_items_1_to_8),
            ["items are numbered [1, 2, 3, 4, 5, 6, 7, 8], expected 1-9 in order"],
        )

    def test_matcher_rejects_an_item_9_without_its_citations(self):
        forged = self.live.replace("Pending review rework", "別のブロック", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(any("item 9" in p for p in _stop_list_problems(forged)))

    def test_matcher_rejects_the_pre_change_list(self):
        problems = _stop_list_problems(self.pre_change)
        for number in NEXT_ACTION_ITEM_NEEDLES:
            self.assertTrue(
                any(f"item {number} " in problem for problem in problems),
                f"item {number} was not flagged: {problems}",
            )

    def test_matcher_rejects_a_changed_byte_identical_item(self):
        forged = self.live.replace("(a) 起動/補充した直後", "(a) 起動直後", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(any("item 5" in p for p in _stop_list_problems(forged)))

    def test_matcher_rejects_a_changed_item_8(self):
        forged = self.live.replace("`no-work-required`", "`no-work`", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(any("item 8" in p for p in _stop_list_problems(forged)))

    def test_matcher_rejects_out_of_order_items(self):
        forged = self.live.replace("\n3. ある step", "\n2. ある step", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(_stop_list_problems(forged))

    def test_matcher_rejects_an_item_without_its_result_name(self):
        forged = self.live.replace("`stop-condition-2`", "`stop-condition-9`", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(any("item 2" in p for p in _stop_list_problems(forged)))

    def test_live_list_is_accepted(self):
        self.assertEqual(_stop_list_problems(self.live), [])


class TestBoundaryTableMapsLastCommitKinds(unittest.TestCase):
    """AC-4 (FR12; IMPLEMENTATION.md C1): the boundary table names its kinds
    (four, and the `review-rework` kind added by
    review-cap-same-feature-rework/task0004) and maps each row to its
    `--last-commit` kind; the sentence that
    decides the turn end says the turn ends on next-action's boundary stop."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.section = _section(cls.text, ONCE_SECTION_HEADING, STOP_REPORT_HEADING)

    def test_table_has_the_kind_column_and_each_row_names_its_kind(self):
        self.assertEqual(_boundary_table_problems(self.section), [])

    def test_the_four_kinds_stay_the_four_rows_of_the_table(self):
        self.assertTrue(_covers_all_phase_boundary_kinds(self.section))

    def test_turn_end_is_decided_by_next_actions_boundary_stop(self):
        self.assertTrue(_once_section_ends_turn_on_boundary_stop(self.section))

    def test_closing_paragraphs_of_the_section_remain(self):
        for label in (
            "**非境界**",
            "**`--pr` との関係**",
            "**対話モードの終了行**",
            "**batch モードの終了行**",
        ):
            with self.subTest(label=label):
                self.assertEqual(self.section.count(label), 1)


class TestBoundaryTableMatchersCanFail(unittest.TestCase):
    """AC-4 / NFR3: negative proofs and non-vacuity guards."""

    @classmethod
    def setUpClass(cls):
        cls.live = _section(_read(SKILL_PATH), ONCE_SECTION_HEADING, STOP_REPORT_HEADING)

    def test_pre_change_table_is_rejected(self):
        # A table with the three-column header only (the shape before
        # develop-next-action-script/task0002), once with the four rows of that
        # time and once with the fifth row of
        # review-cap-same-feature-rework/task0004.
        four_rows = (
            f"{BOUNDARY_TABLE_HEADER}\n|---|---|---|\n"
            "| 通常の step | ...コミット済み | 次の step |\n"
            "| `retrospect` | ...コミット済み | Step C（完了処理） |\n"
            "| verify 失敗時の rework | ...コミット済み | `implement` |\n"
            "| 自動再エントリ | ...コミット済み | 再エントリした step |\n"
        )
        self.assertEqual(len(_extract_boundary_rows(four_rows)), 4)
        self.assertFalse(_covers_all_phase_boundary_kinds(four_rows))
        problems = _boundary_table_problems(four_rows)
        self.assertTrue(any("no `--last-commit` kind column" in p for p in problems))
        self.assertIn("the table has 4 rows, expected 5", problems)
        pre_change = (
            four_rows
            + "| review の rework 待ちの消費 | ...コミット済み | `implement` |\n"
        )
        self.assertEqual(len(_extract_boundary_rows(pre_change)), 5)
        self.assertTrue(_covers_all_phase_boundary_kinds(pre_change))
        problems = _boundary_table_problems(pre_change)
        self.assertTrue(any("no `--last-commit` kind column" in p for p in problems))
        self.assertEqual(
            len([p for p in problems if "does not end with the kind" in p]), 5
        )

    def test_a_misspelled_kind_is_rejected(self):
        forged = self.live.replace("`verify-rework`", "`verify-rework-patch`", 1)
        self.assertNotEqual(forged, self.live)
        self.assertTrue(any("verify" in p for p in _boundary_table_problems(forged)))

    def test_swapped_kinds_are_rejected(self):
        forged = self.live.replace("`step-completed`", "`@@`", 1)
        forged = forged.replace("`retrospect-completed`", "`step-completed`", 1)
        forged = forged.replace("`@@`", "`retrospect-completed`", 1)
        self.assertNotEqual(forged, self.live)
        self.assertEqual(len(_extract_boundary_rows(forged)), 5)
        self.assertTrue(_boundary_table_problems(forged))

    def test_turn_end_matcher_rejects_the_pre_change_sentence(self):
        pre_change = (
            "`--once` 指定時にターンを終える 1 フェーズの境界は次の 4 種。いずれも、\n"
            "該当する状態変化が**コミット済みになった時点で**その場でターンを終える。\n"
        )
        self.assertIn("コミット済みになった時点で", pre_change)
        self.assertFalse(_once_section_ends_turn_on_boundary_stop(pre_change))
        self.assertTrue(_once_section_ends_turn_on_boundary_stop(self.live))


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-7 / NFR3: this module imports the Python standard library only."""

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
