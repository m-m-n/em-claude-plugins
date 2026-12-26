"""Tests for review-cap-same-feature-rework/task0004: SKILL.md of the develop
skill wires the orchestrator to the review rework stops.

Covers task0004 Acceptance Criteria (the task plan of the feature):

- AC-2 (FR1, FR2, TS-3): the turn-end list has items 1 to 9 in order; item 9
  names next-action, the `review-rework-pending` kind and the Rework-pending
  stop and Pending review rework of `references/review-phase.md` Phase R5, and
  carries none of `phase_done`, a reason-code literal, a gate identifier and
  `AskUserQuestion`; items 1 to 8 (items 5, 6 and 8 included) are
  byte-identical to the base commit.
- AC-3 (FR2, FR3, TS-3): the Step B `--last-commit` bullet names exactly the
  six kinds and states when each of the two new kinds is passed; the `stop`
  bullet tells the review rework-pending stop from the `--once` boundary end;
  the call region writes no snake_case name beyond the allowed ones.
- AC-4 (FR3, TS-3): the `--once` boundary table has five rows, the four
  existing ones followed by the `review-rework` row, and the intro sentence
  says five kinds.
- AC-5 (FR4, NFR2, TS-4): the stop report section ends with the new
  paragraph that ties a stop-condition-3 stop on the review step's `failed`
  with a non-null `rework_cap` to the Rework cap stop recovery, states that
  location and content are both carried, and does not cite the legacy
  recovery for that case; the existing section text is its prefix.
- AC-6 (FR2, TS-7): the batch structured-result section lists the review
  rework-pending stop among its occasions and names no terminal-line value.
- Constraints from the task plan: the rewritten regions carry no reason-code
  literal, no `phase_done`, no `state=` form and no version value; the label
  `**batch 自動 rework の系譜 cap**` still occurs exactly once;
  `verify_rework_count` never occurs; the count of `AskUserQuestion` in the
  file is unchanged.

Documentation-only task: structural assertions over the raw text of SKILL.md,
standard library only, no import from another test module, no read of
`feature-docs/`. Every matcher has a negative proof built from the base-commit
text of its region (the BASE_ constants below) and a non-vacuity check of the
sliced region.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

STOP_LIST_HEADING = "### ターンを終わらせていい唯一の条件"
BATCH_NOTE_START = "batch: 停止条件 5 の待機ターンは"
STEP_B_HEADING = "## Step B: 自走ループ"
BACKFILL_LABEL = "**design-system backfill**"
ONCE_HEADING = "## `--once` のフェーズ境界"
NON_BOUNDARY_MARKER = "**非境界**"
STOP_REPORT_HEADING = "## 停止時の報告（停止条件 2-4 のみ）"
RESULT_HEADING = "## バッチ構造化結果"
FILE_END_MARKER = "$ARGUMENTS"
OCCASION_ANCHOR = "ランが終端状態に達したターン: Step C の完了処理（通常完了）"
BOUNDARY_TABLE_HEADER = "| 境界 | ターンが終わる条件 | 次の起動が再開する位置 |"
VERIFY_CAP_LABEL = "**batch 自動 rework の系譜 cap**"

# The six `--last-commit` kinds of the feature (IMPLEMENTATION.md SC7).
SIX_KINDS = (
    "step-completed",
    "retrospect-completed",
    "verify-rework",
    "auto-reentry",
    "review-rework",
    "review-rework-pending",
)
BOUNDARY_ROW_LABELS_AND_KINDS = (
    ("通常の step", "step-completed"),
    ("`retrospect`", "retrospect-completed"),
    ("verify 失敗時の rework", "verify-rework"),
    ("自動再エントリ", "auto-reentry"),
    ("review の rework 待ちの消費", "review-rework"),
)

# Terminal-line values and reason codes that SKILL.md must never write
# (IMPLEMENTATION.md Conventions: SKILL.md names no terminal-line value).
# Declared locally for absence checks only.
REASON_CODE_LITERALS = (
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
TERMINAL_VALUE_LITERALS = ("phase_done", "state=") + REASON_CODE_LITERALS
GATE_IDENTIFIER_LITERALS = ("gate_id", "gate ID")

# Snake-case words the call region may use in backticks: the action values,
# the result members, and names the document already used there.
ALLOWED_SNAKE_TOKENS = frozenset(
    {
        "run_step",
        "auto_resume",
        "step_c",
        "write_set",
        "stop_point",
        "reason_code",
        "in_progress",
        "failed_kind",
        "verified_tip",
    }
)

# The count of `AskUserQuestion` in SKILL.md at the base commit.
BASE_ASK_USER_QUESTION_COUNT = 7

# Item 9 of the turn-end list: what it names, and what it must not carry.
ITEM_9_REQUIRED = (
    "next-action",
    "`review-rework-pending`",
    "review の rework 待ちの停止",
    "`references/review-phase.md`",
    "Phase R5",
    "Rework-pending stop",
    "Pending review rework",
    "`--once` の有無を問わない",
)
ITEM_9_FORBIDDEN = TERMINAL_VALUE_LITERALS + GATE_IDENTIFIER_LITERALS + ("AskUserQuestion",)

# The new stop report paragraph: what it names, and what it must not carry.
STOP_REPORT_PARAGRAPH_REQUIRED = (
    "停止条件 3",
    "`review` step の `failed`",
    "`rework_cap` が null でなければ",
    "`resume_conditions`",
    "`references/review-phase.md`",
    "Phase R5",
    "Rework cap stop",
    "所在と、ブロックが述べる内容の両方",
    "`references/batch-terminal-line.md`",
)
STOP_REPORT_PARAGRAPH_FORBIDDEN = (
    "Legacy review-failure recovery",
    "decision: stop",
    "needs_rework",
    "classification",
    "AskUserQuestion",
)
LEGACY_RECOVERY_LABEL = "Legacy review-failure recovery"

# The base-commit text of each rewritten region, copied verbatim from the base
# commit (a negative sample for each matcher below).
BASE_ITEMS_1_TO_8 = (
    "1. `workflow` 配列の全 step が `completed`、ただし `skipped` の step が\n"
    "   あっても可（design 自身の判断による skip、または tier によるスキップの\n"
    "   いずれも該当。完了処理まで済ませた後）— next-action\n"
    "   （`scripts/next-action.py`。呼び方は Step B）が `step_c` を返したとき\n"
    "2. ある step を 2 回連続で実行しても status が進まない（= スタック。\n"
    "   next-action が `stop-condition-2` の停止を返したとき）\n"
    "3. ある step の status が `failed` / `needs_update`（= ユーザー介入が必要。\n"
    "   next-action が `stop-condition-3` の停止を返したとき。この条件の例外 —\n"
    "   自動再エントリのための `needs_update`、`implement` step の `failed` を\n"
    "   `failed_kind` で絞った自動再開、batch の verify の cap 到達 — も\n"
    "   next-action が判定する。詳細は Step B の「停止条件 3 との優先関係」と\n"
    "   「batch: implement の failed_kind による自動再開」参照）\n"
    "4. workflow.yaml の YAML parse エラー（= リカバリ不能。next-action が\n"
    "   `stop-condition-4` の停止を返したとき）\n"
    "5. implement フェーズでバックグラウンド implementer の完了通知を待つとき\n"
    "   （= キューループが定める正常な待機。次の 2 形がある:\n"
    "   (a) 起動/補充した直後、(b) failed 発生後のドレイン中 — 新規投入は\n"
    "   止めて in-flight の完了通知だけを待ち、全て回収してからユーザー三択を\n"
    "   出す（batch: 三択の代わりにタスクごと 1 回だけ自動 retry、2 回目の\n"
    "   failed で中断 — `batch-mode.md` の Non-packet gates 表、\n"
    "   `implement.failed-task`）。通知で起こされたら reconcile\n"
    "   → 補充（ドレイン中は補充しない）→\n"
    "   また待つ。queue_stop_guard hook が「空きスロットがあるのに補充せず\n"
    "   終える」ターンだけを exit 2 で弾き、failed 存在時はブロックしない）\n"
    "6. Step 0 の git-setup ゲートが中断を報告したとき\n"
    "   （gitleaks 不在 / git リポジトリでない / guard 失敗）\n"
    "7. `--once` 指定時、1 フェーズが完了したとき（= next-action が境界の `stop`\n"
    "   を返したとき。フェーズ境界の定義は下記「`--once` のフェーズ境界」参照）\n"
    "8. Step A の事前見積りが「対応すべき作業が無い」と判定し、ワークフローを\n"
    "   開始せず停止するとき（stop point `no-work-required`。判定手順は\n"
    "   Step A 参照）\n"
)
BASE_LAST_COMMIT_BULLET = (
    "- `--last-commit KIND STEP`: 直前にコミットした状態変化が `--once` の境界\n"
    "  （下記「`--once` のフェーズ境界」の表）のいずれかのときだけ、次の呼び出しに\n"
    "  付ける。KIND は表の KIND 列の値（`step-completed` / `retrospect-completed` /\n"
    "  `verify-rework` / `auto-reentry`）、STEP はその状態変化を起こした実行の\n"
    "  step。`auto_resume` の `write_set` のコミット、`in_progress` への更新、\n"
    "  design-system backfill のコミット、cap 到達時に verify の `failed` を書く\n"
    "  コミットでは付けない\n"
)
BASE_STOP_BULLET = (
    "- `stop`: ターンを終える。`stop_point` と `reason_code` は、batch の構造化結果\n"
    "  （下記「バッチ構造化結果」）と停止時の報告（下記「停止時の報告」）の値に\n"
    "  そのまま使う。`stop_point` が null の `stop` は `--once` の境界での終了で、\n"
    "  下記「`--once` のフェーズ境界」の終了行を出す\n"
)
BASE_BOUNDARY_INTRO_AND_TABLE = (
    "`--once` 指定時にターンを終える 1 フェーズの境界は次の 4 種。いずれも、\n"
    "該当する状態変化が**コミット済みになった時点で**成り立つ。境界かどうかは\n"
    "next-action が判定し、境界の `stop`（`stop_point` が null）を返したらその場で\n"
    "ターンを終える。下表は、どの状態変化がどの `--last-commit` の KIND になるか\n"
    "（Step B の `--last-commit` に渡す値）を定める。\n"
    "\n"
    "| 境界 | ターンが終わる条件 | 次の起動が再開する位置 | `--last-commit` の KIND |\n"
    "|---|---|---|---|\n"
    "| 通常の step | step の `status` が `completed`（`skipped`（design 自身の skip、または tier による skip）でも可）になり、コミット済み | 次の step | `step-completed` |\n"
    "| `retrospect` | `retrospect` が `completed` に達し、コミット済み（Step C（完了処理）はここでは実行せず、独立した 1 フェーズとして次の起動に持ち越す） | Step C（完了処理） | `retrospect-completed` |\n"
    "| verify 失敗時の rework | rework パッチを適用し、`implement` と `verify` を `pending` に戻し、コミット済み | `implement` | `verify-rework` |\n"
    "| 自動再エントリ | ルーティングパッチを適用してコミット済み（implement I.2.c の `create-plan` → `needs_update`、rework の spec-change 遷移による `create-spec` → `needs_update`、またはアップグレード手順による `create-spec` → `needs_update` / `create-plan` → `needs_update`） | 再エントリした step | `auto-reentry` |\n"
    "\n"
)
BASE_STOP_REPORT_SECTION = (
    "## 停止時の報告（停止条件 2-4 のみ）\n"
    "\n"
    "batch: 下記 3 件に加えて、停止条件 6、フェーズ内のゲート中断、Step A の\n"
    "feature 解決失敗、commit-docs.sh の 2 回目の exit 4 によるフェーズ中断、\n"
    "Step C 内の中断、そして implement / verify フェーズが定める終端停止\n"
    "（下記「バッチ構造化結果」が列挙する停止点のすべてを含む）は、いずれも\n"
    "`${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の出力抑制規律が定める\n"
    "停止/中断の例外であり、対話時と同じ内容を全文報告する。この報告は、下記\n"
    "「バッチ構造化結果」が定める規則に従い、そのターンの最後の assistant\n"
    "メッセージより前のメッセージで出力する。停止の原因・影響範囲・リカバリ\n"
    "手順は、この報告に加えて、構造化結果の値の中にも全文で運ぶ —\n"
    "原因と影響範囲は `detail` に、リカバリ手順は `resume_conditions` に。\n"
    "この報告は追加であり、置き換えではない。\n"
    "\n"
    "- スタック: `{step} が {status} のままだよ。フェーズ出力を確認してね`\n"
    "- 中断: `{step} が {status} のため中断。再開するには /em-workflow:develop を実行してね`\n"
    "- YAML エラー: 内容と `git restore` 等のリカバリ案を報告\n"
    "\n"
    "停止条件 3 が `review` step の `failed` で発火して停止するときは、この\n"
    "報告と、batch では `resume_conditions` の値が、\n"
    "`references/review-phase.md` の Phase R5 の Legacy review-failure recovery ブロックが定める復旧手順を運ぶ。\n"
    "運ぶのは、そのブロックの所在と、ブロックが述べる内容の両方であり、所在\n"
    "だけを示すことは認めない（全文で運ぶ規則は\n"
    "`references/batch-terminal-line.md` が持つ）。ここでは手順の内容を繰り返さない。\n"
    "\n"
    "この報告が運ぶリカバリ手順は、上の 3 件のテンプレートが指す手順を含めて、\n"
    "`references/batch-terminal-line.md` の `resume_conditions` の規則に従う。\n"
    "各手順は先頭にその規則のラベルを置き、AI で実行できる手順を人が判断する\n"
    "手順より先に並べ、人が判断する手順にはその理由を付ける。この形は、batch\n"
    "実行の値でも、対話実行の報告でも同じ形で出す。\n"
    "\n"
)
# The terminal-turn occasion item of 「バッチ構造化結果」 as it stands on main
# before this feature (emit-batch-result-script/task0002 rewrote the section
# into a two-item list; the first item lists the terminal occasions).
BASE_OCCASION_PARAGRAPH = (
    "- ランが終端状態に達したターン: Step C の完了処理（通常完了）、\n"
    "  `--once` のフェーズ境界で終わるターン、そして\n"
    "  `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` の\n"
    "  `## Stop point coverage` 表が列挙する停止点のすべて"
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
    # All whitespace goes: this document hard-wraps Japanese prose without a
    # space at the break point.
    return re.sub(r"\s+", "", text)


def _has(text, phrase):
    return _strip_ws(phrase) in _strip_ws(text)


def _forge(source, old, new):
    """Replace `old` by `new` once; fail loudly when the sample is vacuous."""
    assert old in source, f"non-vacuity: {old!r} must occur in the sample"
    forged = source.replace(old, new, 1)
    assert forged != source
    return forged


# --- slicers ----------------------------------------------------------------


def _stop_list(text):
    """The heading, its lead-in and the numbered items, up to the batch note."""
    return _section(text, STOP_LIST_HEADING, BATCH_NOTE_START)


def _numbered_items(block):
    """Numbered items as (number, raw_text) in order; raw_text keeps the item's
    own lines and the blank line that follows it when one follows."""
    items = []
    current = None
    for line in block.splitlines(keepends=True):
        head = re.match(r"(\d+)\. ", line)
        if head:
            current = [int(head.group(1)), line]
            items.append(current)
        elif current is not None and (line.startswith("   ") or line.strip() == ""):
            current[1] += line
        else:
            current = None
    return [(number, raw) for number, raw in items]


def _call_region(text):
    """The head of Step B: from its heading to the design-system backfill label."""
    return _section(text, STEP_B_HEADING, BACKFILL_LABEL)


def _bullets(region):
    """Top-level bullets of `region`: a line starting with `- ` plus the
    indented lines that continue it."""
    bullets = []
    current = None
    for line in region.splitlines():
        if line.startswith("- "):
            current = [line]
            bullets.append(current)
        elif current is not None and line.startswith("  "):
            current.append(line)
        else:
            current = None
    return ["\n".join(lines) for lines in bullets]


def _bullet_starting(region, head):
    matching = [b for b in _bullets(region) if b.startswith(head)]
    return matching[0] if len(matching) == 1 else None


def _once_section(text):
    return _section(text, ONCE_HEADING, STOP_REPORT_HEADING)


def _stop_report_section(text):
    return _section(text, STOP_REPORT_HEADING, RESULT_HEADING)


def _result_section(text):
    return _section(text, RESULT_HEADING, FILE_END_MARKER)


def _occasion_paragraph(section):
    """The list item that opens with the occasion anchor, up to the next
    top-level list item or the end of its paragraph."""
    for paragraph in section.split("\n\n"):
        for item in re.split(r"\n(?=- )", paragraph):
            if item.startswith(f"- {OCCASION_ANCHOR}"):
                return item
    raise ValueError("no paragraph holds the occasion anchor")


# --- matchers ---------------------------------------------------------------


def _stop_list_problems(block):
    """AC-2: items 1 to 9 in order; item 9 names its citations and carries no
    terminal-line value, gate identifier or `AskUserQuestion`; items 1 to 8
    are byte-identical to the base commit."""
    items = _numbered_items(block)
    numbers = [number for number, _ in items]
    if numbers != list(range(1, 10)):
        return [f"items are numbered {numbers}, expected 1-9 in order"]
    problems = []
    live = dict(items)
    base = dict(_numbered_items(BASE_ITEMS_1_TO_8))
    for number in range(1, 9):
        if live[number] != base[number]:
            problems.append(f"item {number} differs from the base commit")
    item_9 = live[9]
    for needle in ITEM_9_REQUIRED:
        if not _has(item_9, needle):
            problems.append(f"item 9 does not say {needle!r}")
    for literal in ITEM_9_FORBIDDEN:
        if literal in item_9:
            problems.append(f"item 9 carries {literal!r}")
    return problems


def _last_commit_problems(region):
    """AC-3: the `--last-commit` bullet names exactly the six kinds, keeps its
    phrases, and states when each of the two new kinds is passed."""
    bullet = _bullet_starting(region, "- `--last-commit KIND STEP`")
    if bullet is None:
        return ["the --last-commit bullet is absent or not unique"]
    problems = []
    kinds = re.findall(r"`([a-z]+(?:-[a-z]+)+)`", bullet)
    if sorted(kinds) != sorted(SIX_KINDS):
        problems.append(f"the bullet names the kinds {sorted(kinds)}")
    for phrase in ("KIND STEP", "直前にコミットした", "付けない", "backfill"):
        if not _has(bullet, phrase):
            problems.append(f"the bullet does not say {phrase!r}")
    sentences = bullet.split("。")
    when_passed = {
        "review-rework-pending": (
            "`review-rework-pending`",
            "コミットした直後",
            "`--once` の有無を問わず",
            "`review`",
        ),
        "review-rework": (
            "`review-rework`",
            "適用してコミットした直後",
            "`review`",
            "Pending review rework",
        ),
    }
    for kind, phrases in when_passed.items():
        if not any(all(_has(s, p) for p in phrases) for s in sentences):
            problems.append(f"the bullet does not state when {kind} is passed")
    return problems


def _stop_bullet_problems(region):
    """AC-3: the `stop` bullet keeps its phrases and tells the review
    rework-pending stop from the `--once` boundary end."""
    bullet = _bullet_starting(region, "- `stop`:")
    if bullet is None:
        return ["the stop bullet is absent or not unique"]
    problems = []
    for phrase in (
        "`stop_point`",
        "`reason_code`",
        "構造化結果",
        "停止時の報告",
        "null の `stop`",
        "`--once`",
        "`review-rework-pending`",
        "review の rework 待ちの停止",
        "対話の終了行は出さない",
        "batch では構造化結果のみを出す",
    ):
        if not _has(bullet, phrase):
            problems.append(f"the stop bullet does not say {phrase!r}")
    return problems


def _snake_problems(region):
    """AC-3: the call region writes no snake_case name beyond the allowed ones."""
    return [
        f"unknown snake-case name {token!r}"
        for token in re.findall(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`", region)
        if token not in ALLOWED_SNAKE_TOKENS
    ]


def _boundary_rows(section):
    if BOUNDARY_TABLE_HEADER not in section:
        return []
    rest = section[section.index(BOUNDARY_TABLE_HEADER):]
    rows = []
    for line in rest.splitlines()[2:]:
        if not line.startswith("|"):
            break
        rows.append(line)
    return rows


def _boundary_problems(section):
    """AC-4: five kinds in the intro; five rows in order, the fifth being the
    `review-rework` row with its resume position."""
    problems = []
    if not _has(section, "境界は次の 5 種"):
        problems.append("the intro sentence does not say five kinds")
    rows = _boundary_rows(section)
    if len(rows) != 5:
        return problems + [f"the table has {len(rows)} rows, expected 5"]
    for (label, kind), row in zip(BOUNDARY_ROW_LABELS_AND_KINDS, rows):
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if label not in cells[0]:
            problems.append(f"row {label!r} is out of order or missing")
        if cells[-1] != f"`{kind}`":
            problems.append(f"row {label!r} does not end with the kind `{kind}`")
    cells = [cell.strip() for cell in rows[4].strip().strip("|").split("|")]
    for needle in ("Pending review rework", "`implement`", "`review`", "`pending`", "文書のみの回", "コミット済み"):
        if needle not in cells[1]:
            problems.append(f"the review-rework condition does not say {needle!r}")
    for needle in ("`implement`", "`review`", "文書のみの回"):
        if needle not in cells[2]:
            problems.append(f"the review-rework resume position does not say {needle!r}")
    return problems


def _stop_report_problems(section):
    """AC-5: the existing section text is a prefix; the section ends with the
    new plain paragraph about the Rework cap stop recovery."""
    problems = []
    if not section.startswith(BASE_STOP_REPORT_SECTION.rstrip("\n")):
        problems.append("the existing section text is not the prefix")
    if section.count(LEGACY_RECOVERY_LABEL) != 1:
        problems.append("the Legacy recovery label does not occur exactly once")
    paragraphs = [p for p in section.split("\n\n") if p.strip()]
    base_paragraphs = [p for p in BASE_STOP_REPORT_SECTION.split("\n\n") if p.strip()]
    if len(paragraphs) != len(base_paragraphs) + 1 or paragraphs[:-1] != base_paragraphs:
        return problems + ["the section does not end with exactly one new paragraph"]
    last = paragraphs[-1]
    if last.startswith(("- ", "|", "#", "`" * 3, "1. ")):
        problems.append("the new paragraph is not a plain paragraph")
    for needle in STOP_REPORT_PARAGRAPH_REQUIRED:
        if not _has(last, needle):
            problems.append(f"the new paragraph does not say {needle!r}")
    for literal in STOP_REPORT_PARAGRAPH_FORBIDDEN:
        if literal in last:
            problems.append(f"the new paragraph carries {literal!r}")
    return problems


def _occasion_problems(paragraph):
    """AC-6: the occasion list keeps its phrases, adds the review rework-pending
    stop, and names no terminal-line value."""
    problems = []
    for phrase in (
        OCCASION_ANCHOR,
        "`--once` のフェーズ境界で終わるターン",
        "review の rework 待ちの停止で終わるターン",
    ):
        if not _has(paragraph, phrase):
            problems.append(f"the occasion paragraph does not say {phrase!r}")
    for literal in TERMINAL_VALUE_LITERALS:
        if literal in paragraph:
            problems.append(f"the occasion paragraph carries {literal!r}")
    return problems


def _region_literal_problems(region):
    """Constraint of the task plan: a rewritten region carries no terminal-line
    value, reason-code literal or version value."""
    problems = [f"carries {literal!r}" for literal in TERMINAL_VALUE_LITERALS if literal in region]
    problems += [f"carries the version value {m}" for m in re.findall(r"\b\d+\.\d+\.\d+\b", region)]
    return problems


# ===========================================================================
# AC-2: the turn-end list
# ===========================================================================


class TestTurnEndListItem9(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.block = _stop_list(cls.text)

    def test_ac2_non_vacuity_the_block_is_the_stop_list(self):
        self.assertIn("1. `workflow` 配列の全 step", self.block)
        self.assertIn("8. Step A の事前見積り", self.block)
        self.assertNotIn(BATCH_NOTE_START, self.block)

    def test_ac2_the_list_has_items_1_to_9_and_item_9_is_wired(self):
        self.assertEqual(_stop_list_problems(self.block), [])

    def test_ac2_item_9_sits_after_item_8_and_before_the_batch_note(self):
        self.assertLess(self.text.index("\n8. Step A"), self.text.index("\n9. batch で"))
        self.assertLess(self.text.index("\n9. batch で"), self.text.index(BATCH_NOTE_START))

    def test_ac2_items_1_to_8_are_a_byte_exact_prefix_of_the_list(self):
        self.assertIn(BASE_ITEMS_1_TO_8 + "9. ", self.text)


class TestTurnEndListMatcherCanFail(unittest.TestCase):
    """AC-2 negative proofs built from the base-commit list."""

    @classmethod
    def setUpClass(cls):
        cls.live = _stop_list(_read(SKILL_PATH))
        cls.base_list = f"{STOP_LIST_HEADING}\n\n{BASE_ITEMS_1_TO_8}\n"

    def test_the_base_commit_list_is_rejected(self):
        numbers = [n for n, _ in _numbered_items(self.base_list)]
        self.assertEqual(numbers, list(range(1, 9)))
        self.assertEqual(
            _stop_list_problems(self.base_list),
            ["items are numbered [1, 2, 3, 4, 5, 6, 7, 8], expected 1-9 in order"],
        )

    def test_a_list_without_item_9_text_is_rejected(self):
        start = self.live.index("9. batch で")
        forged = self.live[:start] + "9. 別の条件\n\n"
        self.assertEqual(
            [n for n, _ in _numbered_items(forged)], list(range(1, 10))
        )
        self.assertTrue(_stop_list_problems(forged))

    def test_a_changed_item_5_is_rejected(self):
        forged = _forge(self.live, "(a) 起動/補充した直後", "(a) 起動直後")
        self.assertIn("item 5 differs from the base commit", _stop_list_problems(forged))

    def test_a_changed_item_6_is_rejected(self):
        forged = _forge(self.live, "gitleaks 不在", "gitleaks が無い")
        self.assertIn("item 6 differs from the base commit", _stop_list_problems(forged))

    def test_a_changed_item_8_is_rejected(self):
        forged = _forge(self.live, "`no-work-required`", "`no-work`")
        self.assertIn("item 8 differs from the base commit", _stop_list_problems(forged))

    def test_an_item_9_naming_a_terminal_value_is_rejected(self):
        for literal in ("phase_done", "step_stuck", "gate_id", "AskUserQuestion"):
            with self.subTest(literal=literal):
                forged = _forge(self.live, "Phase R5 の", f"Phase R5 の {literal} の")
                self.assertIn(f"item 9 carries {literal!r}", _stop_list_problems(forged))

    def test_an_item_9_without_its_citation_is_rejected(self):
        forged = _forge(self.live, "Pending review rework", "別のブロック")
        self.assertIn(
            "item 9 does not say 'Pending review rework'", _stop_list_problems(forged)
        )

    def test_an_item_9_without_the_kind_is_rejected(self):
        forged = _forge(self.live, "`review-rework-pending` の KIND", "別の KIND")
        self.assertIn(
            "item 9 does not say '`review-rework-pending`'", _stop_list_problems(forged)
        )


# ===========================================================================
# AC-3: the Step B call description
# ===========================================================================


class TestStepBLastCommitAndStopBullets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.region = _call_region(_read(SKILL_PATH))

    def test_ac3_non_vacuity_the_region_holds_both_bullets(self):
        self.assertIsNotNone(_bullet_starting(self.region, "- `--last-commit KIND STEP`"))
        self.assertIsNotNone(_bullet_starting(self.region, "- `stop`:"))
        self.assertNotIn(BACKFILL_LABEL, self.region)

    def test_ac3_last_commit_bullet_names_the_six_kinds_and_when_each_new_kind_is_passed(self):
        self.assertEqual(_last_commit_problems(self.region), [])

    def test_ac3_stop_bullet_tells_the_rework_pending_stop_from_the_once_boundary_end(self):
        self.assertEqual(_stop_bullet_problems(self.region), [])

    def test_ac3_call_region_writes_no_snake_case_name_beyond_the_allowed_ones(self):
        self.assertEqual(_snake_problems(self.region), [])


class TestStepBMatchersCanFail(unittest.TestCase):
    """AC-3 negative proofs; the base-commit bullets are the samples."""

    @classmethod
    def setUpClass(cls):
        cls.region = _call_region(_read(SKILL_PATH))

    def test_the_base_commit_last_commit_bullet_is_rejected(self):
        problems = _last_commit_problems(BASE_LAST_COMMIT_BULLET)
        self.assertTrue(any("names the kinds" in p for p in problems), problems)
        self.assertIn(
            "the bullet does not state when review-rework-pending is passed", problems
        )
        self.assertIn("the bullet does not state when review-rework is passed", problems)

    def test_the_base_commit_stop_bullet_is_rejected(self):
        problems = _stop_bullet_problems(BASE_STOP_BULLET)
        self.assertIn(
            "the stop bullet does not say '`review-rework-pending`'", problems
        )
        self.assertIn(
            "the stop bullet does not say 'review の rework 待ちの停止'", problems
        )

    def test_the_base_commit_bullets_keep_the_phrases_the_matchers_pin(self):
        # Non-vacuity: the base bullets parse as the bullets the matchers look for.
        self.assertIsNotNone(_bullet_starting(BASE_LAST_COMMIT_BULLET, "- `--last-commit KIND STEP`"))
        self.assertIsNotNone(_bullet_starting(BASE_STOP_BULLET, "- `stop`:"))

    def test_a_kind_named_twice_is_rejected(self):
        forged = _forge(self.region, "と、Pending review rework", "と、`step-completed` と、Pending review rework")
        self.assertTrue(any("names the kinds" in p for p in _last_commit_problems(forged)))

    def test_a_missing_kind_is_rejected(self):
        forged = _forge(self.region, "`auto-reentry` と、", "と、")
        self.assertTrue(any("names the kinds" in p for p in _last_commit_problems(forged)))

    def test_a_pending_kind_without_its_occasion_is_rejected(self):
        forged = _forge(self.region, "`--once` の有無を問わず", "")
        self.assertIn(
            "the bullet does not state when review-rework-pending is passed",
            _last_commit_problems(forged),
        )

    def test_a_review_rework_kind_without_its_occasion_is_rejected(self):
        forged = _forge(self.region, "適用してコミットした直後に", "適用した後に")
        self.assertIn(
            "the bullet does not state when review-rework is passed",
            _last_commit_problems(forged),
        )

    def test_a_stop_bullet_without_the_batch_result_sentence_is_rejected(self):
        forged = _forge(self.region, "batch では構造化結果のみを出す", "batch では何もしない")
        self.assertIn(
            "the stop bullet does not say 'batch では構造化結果のみを出す'",
            _stop_bullet_problems(forged),
        )

    def test_a_new_snake_case_name_is_rejected(self):
        forged = _forge(self.region, "`review-rework-pending`\n  の KIND", "`rework_pending_round`\n  の KIND")
        self.assertEqual(
            _snake_problems(forged), ["unknown snake-case name 'rework_pending_round'"]
        )


# ===========================================================================
# AC-4: the `--once` boundary section
# ===========================================================================


class TestOnceBoundarySection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _once_section(_read(SKILL_PATH))

    def test_ac4_non_vacuity_the_section_holds_the_table_and_the_non_boundary_note(self):
        self.assertIn(BOUNDARY_TABLE_HEADER, self.section)
        self.assertIn(NON_BOUNDARY_MARKER, self.section)

    def test_ac4_the_table_has_five_rows_and_the_intro_says_five_kinds(self):
        self.assertEqual(_boundary_problems(self.section), [])

    def test_ac4_the_review_rework_row_is_the_last_row(self):
        rows = _boundary_rows(self.section)
        self.assertEqual(len(rows), 5)
        self.assertIn("review の rework 待ちの消費", rows[4])


class TestOnceBoundaryMatcherCanFail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _once_section(_read(SKILL_PATH))

    def test_the_base_commit_table_is_rejected(self):
        self.assertEqual(len(_boundary_rows(BASE_BOUNDARY_INTRO_AND_TABLE)), 4)
        problems = _boundary_problems(BASE_BOUNDARY_INTRO_AND_TABLE)
        self.assertIn("the intro sentence does not say five kinds", problems)
        self.assertIn("the table has 4 rows, expected 5", problems)

    def test_a_table_with_the_new_row_before_the_last_old_row_is_rejected(self):
        rows = _boundary_rows(self.section)
        swapped = self.section.replace(rows[3] + "\n" + rows[4], rows[4] + "\n" + rows[3], 1)
        self.assertNotEqual(swapped, self.section)
        self.assertTrue(_boundary_problems(swapped))

    def test_a_new_row_with_another_kind_is_rejected(self):
        forged = _forge(self.section, "| `review-rework` |", "| `verify-rework` |")
        self.assertIn(
            "row 'review の rework 待ちの消費' does not end with the kind `review-rework`",
            _boundary_problems(forged),
        )

    def test_a_new_row_without_the_docs_only_resume_position_is_rejected(self):
        forged = _forge(self.section, "`implement`（文書のみの回では `review`）", "`implement`")
        self.assertIn(
            "the review-rework resume position does not say '文書のみの回'",
            _boundary_problems(forged),
        )

    def test_an_intro_naming_four_kinds_is_rejected(self):
        forged = _forge(self.section, "次の 5 種", "次の 4 種")
        self.assertIn("the intro sentence does not say five kinds", _boundary_problems(forged))


# ===========================================================================
# AC-5: the stop report section
# ===========================================================================


class TestStopReportSection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _stop_report_section(_read(SKILL_PATH))

    def test_ac5_non_vacuity_the_section_holds_the_legacy_paragraph(self):
        self.assertIn(LEGACY_RECOVERY_LABEL, self.section)
        self.assertIn("- スタック:", self.section)

    def test_ac5_the_section_ends_with_the_new_paragraph_and_keeps_its_text_as_prefix(self):
        self.assertEqual(_stop_report_problems(self.section), [])


class TestStopReportMatcherCanFail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _stop_report_section(_read(SKILL_PATH))

    def test_the_base_commit_section_is_rejected(self):
        self.assertEqual(
            _stop_report_problems(BASE_STOP_REPORT_SECTION),
            ["the section does not end with exactly one new paragraph"],
        )

    def test_a_changed_prefix_is_rejected(self):
        forged = _forge(self.section, "この報告は追加であり、置き換えではない。", "この報告は追加である。")
        self.assertIn(
            "the existing section text is not the prefix", _stop_report_problems(forged)
        )

    def test_a_paragraph_citing_the_legacy_recovery_is_rejected(self):
        forged = _forge(self.section, "上の復旧手順の代わりに", f"{LEGACY_RECOVERY_LABEL} の代わりに")
        problems = _stop_report_problems(forged)
        self.assertIn("the Legacy recovery label does not occur exactly once", problems)
        self.assertIn(
            f"the new paragraph carries {LEGACY_RECOVERY_LABEL!r}", problems
        )

    def test_a_paragraph_naming_only_the_location_is_rejected(self):
        forged = _forge(
            self.section,
            "そのブロックの所在と、ブロックが述べる内容の\n両方であり",
            "そのブロックの所在であり",
        )
        self.assertIn(
            "the new paragraph does not say '所在と、ブロックが述べる内容の両方'",
            _stop_report_problems(forged),
        )

    def test_a_paragraph_without_the_rework_cap_condition_is_rejected(self):
        forged = _forge(self.section, "`rework_cap` が null でなければ", "上限に達していれば")
        self.assertIn(
            "the new paragraph does not say '`rework_cap` が null でなければ'",
            _stop_report_problems(forged),
        )

    def test_a_paragraph_with_a_forbidden_word_is_rejected(self):
        for word in ("decision: stop", "needs_rework", "classification", "AskUserQuestion"):
            with self.subTest(word=word):
                forged = self.section.rstrip("\n") + f"\n{word}\n"
                self.assertIn(
                    f"the new paragraph carries {word!r}", _stop_report_problems(forged)
                )

    def test_a_paragraph_made_a_list_item_is_rejected(self):
        forged = _forge(
            self.section,
            "停止条件 3 が `review` step の `failed` で発火して停止するときに、",
            "- 停止条件 3 が `review` step の `failed` で発火して停止するときに、",
        )
        self.assertIn("the new paragraph is not a plain paragraph", _stop_report_problems(forged))


# ===========================================================================
# AC-6: the batch structured-result section
# ===========================================================================


class TestStructuredResultOccasion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _result_section(_read(SKILL_PATH))
        cls.paragraph = _occasion_paragraph(cls.section)

    def test_ac6_non_vacuity_the_paragraph_is_the_occasion_list(self):
        self.assertTrue(_has(self.paragraph, "`## Stop point coverage` 表が列挙する停止点のすべて"))
        self.assertTrue(_has(self.paragraph, "Step C の完了処理（通常完了）"))
        # The slice stops at the non-terminal item.
        self.assertNotIn("ランが終端状態に達しないまま", self.paragraph)

    def test_ac6_the_occasion_list_adds_the_review_rework_pending_stop(self):
        self.assertEqual(_occasion_problems(self.paragraph), [])

    def test_ac6_the_section_names_no_terminal_line_value(self):
        for literal in TERMINAL_VALUE_LITERALS:
            with self.subTest(literal=literal):
                self.assertNotIn(literal, self.section)


class TestStructuredResultMatcherCanFail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paragraph = _occasion_paragraph(_result_section(_read(SKILL_PATH)))

    def test_the_base_commit_paragraph_is_rejected(self):
        self.assertEqual(
            _occasion_problems(BASE_OCCASION_PARAGRAPH),
            ["the occasion paragraph does not say 'review の rework 待ちの停止で終わるターン'"],
        )

    def test_a_paragraph_without_the_kept_once_phrase_is_rejected(self):
        forged = _forge(self.paragraph, "`--once` のフェーズ境界で終わる", "`--once` の境界で終わる")
        self.assertTrue(_occasion_problems(forged))

    def test_a_paragraph_naming_a_terminal_value_is_rejected(self):
        forged = _forge(self.paragraph, "review の rework 待ちの停止", "review の rework 待ちの停止（phase_done）")
        self.assertIn(
            "the occasion paragraph carries 'phase_done'", _occasion_problems(forged)
        )


# ===========================================================================
# Constraints of the task plan
# ===========================================================================


class TestRewrittenRegionConstraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.regions = {
            "stop list": _stop_list(cls.text),
            "Step B call region": _call_region(cls.text),
            "boundary section": _once_section(cls.text),
        }

    def test_the_three_rewritten_regions_carry_no_terminal_value_or_version_value(self):
        for name, region in self.regions.items():
            with self.subTest(region=name):
                self.assertEqual(_region_literal_problems(region), [])

    def test_the_region_matcher_rejects_forged_regions(self):
        sample = self.regions["stop list"]
        for literal in ("phase_done", "step_stuck", "state=completed"):
            with self.subTest(literal=literal):
                self.assertTrue(_region_literal_problems(sample + literal))
        self.assertTrue(_region_literal_problems(sample + "version 1.2.3"))

    def test_the_verify_cap_label_occurs_exactly_once(self):
        self.assertEqual(self.text.count(VERIFY_CAP_LABEL), 1)

    def test_verify_rework_count_never_occurs(self):
        self.assertNotIn("verify_rework_count", self.text)

    def test_the_count_of_ask_user_question_is_unchanged(self):
        self.assertEqual(self.text.count("AskUserQuestion"), BASE_ASK_USER_QUESTION_COUNT)


if __name__ == "__main__":
    unittest.main()
