# Feature: workflow-transition-script

## Overview

implement フェーズの「capture → refresh → workflow.yaml の書き込み → `commit-docs.sh` → exit 4 時の 1 回の再試行」の手順を `scripts/workflow-transition.py` に、phase-state の冪等な upsert を `scripts/phase-state.py upsert` にまとめる。散文で繰り返し書かれている手順をスクリプトの呼び出しに置き換え、すべての呼び出し箇所を capture を先に行う形に揃える。要件の詳細は `REQUIREMENTS.md` を参照する。

## Objectives

- 散文で 7 箇所以上に書かれている capture → refresh → workflow.yaml の書き込み → `commit-docs.sh` → exit 4 時の 1 回の再試行の手順を、1 本のスクリプト（`scripts/workflow-transition.py`）に置き換える。
- phase-state の ID の一意性・冪等な upsert のルールと、phase-state の exit 4 回復でのその利用を、1 本のスクリプト（`scripts/phase-state.py upsert`）に置き換える。
- すべての呼び出し箇所を capture を先に行う形に揃え、移行途中の 2 つの書き方が混在する状態をなくす。

## User Stories

### US1: implement フェーズの状態遷移を 1 回の呼び出しで記録・commit する
As a develop オーケストレーター, I want to `workflow-transition.py` を 1 回呼んで状態遷移の書き込みと commit を済ませる, so that 同じ手順を散文から毎回組み立てずに済む.

**Acceptance Criteria:**
- [ ] AC1: `workflow-transition.py` が 7 つの op のそれぞれで capture → refresh → queue-state → 書き込み → commit を行い、`{committed, commit, retried, stop_reason}` を返す。
- [ ] AC2: 書き込み集合は `queue-state.py` の出力から導く。散文が実装者の報告から事実を取る箇所は、op の引数とオーケストレーターの入力ファイルを加える。
- [ ] AC3: `--on-exit4 stop` は routeback で必須、他の op では拒否され、0 以外の commit の終了を再試行しない停止にする。

### US2: phase-state にレコードを冪等に upsert する
As a develop オーケストレーター, I want to `phase-state.py upsert` でレコードを書く, so that ID の一意性と冪等性の判定を散文から組み立てずに済む.

**Acceptance Criteria:**
- [ ] AC4: `phase-state.py upsert` が冪等性のルールに従って noop / written / protocol_error を返し、noop と protocol_error ではファイルに触らない。
- [ ] AC7: 計画に、phase-state のどの検査をどの検証器が持つかが書いてある（FR8）。

### US3: 散文をスクリプト呼び出しに置き換える
As a develop オーケストレーター, I want to 該当する散文がスクリプトの呼び出しになっている, so that 呼び出し箇所が capture を先に行う 1 つの形に揃う.

**Acceptance Criteria:**
- [ ] AC5: implement-phase.md / phase-state.md / SKILL.md の名指しした箇所がスクリプトを呼ぶ。「Idiom split is transitional」の段落が無くなり、refresh してから capture する書き方が残っていない（batch-abort の段落と phase-state の exit 4 回復を含む）。
- [ ] AC6: 散文が定めるケースのテストがあり、実装前に失敗を確かめてあり、実装後に `python3 -m unittest discover -s tests` の全体が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** workflow-transition.py の CLI。`python3 em-workflow/scripts/workflow-transition.py --op start|launch|wake|routeback|gate-rejected|abort|complete --feature F --project-root P [op ごとの引数]`。長いオプションだけを受け付け、argparse は `allow_abbrev=False`。終了コードは `queue-state.py` に合わせる。0 は標準出力に JSON の結果がちょうど 1 つあることを表す。引数エラーは標準出力を空のまま exit 2。integration worktree は `P/.claude/worktrees/em-workflow/F/integration`、ブランチはリテラルの `em-workflow/F/integration` として導く。
- **FR2:** 固定された遷移の順序。どの op も (1) ブランチ ref から先端を capture（`git -C {iw} rev-parse em-workflow/F/integration`。HEAD は使わない）、(2) refresh（`git -C {iw} reset --hard em-workflow/F/integration`。capture した SHA ではなくブランチ名）、(3) refresh 後のツリーで `queue-state.py` を同じ `--feature` / `--project-root` で実行、(4) その出力と op の引数から書き込み集合を導出、(5) workflow.yaml を書き込み、(6) `commit-docs.sh {iw} <op の件名> <capture した先端>` の順で動く。commit が exit 4 のとき（routeback を除く。FR5）は、再 capture・refresh・`queue-state.py` の再実行を行い、書き込み集合を元から導き直し（古い差分を再生しない）、書き直して `commit-docs.sh` を 1 回だけ再試行する。2 回目の exit 4 では `stop_reason` を立てて止まる。
- **FR3:** op ごとの書き込み集合（意味・commit の件名は変えない）。
  - start（Step I.1）: `implement.status=in_progress`。`base_commit` は無いときだけ capture した先端（resume / rework の再入時は保つ。exit 4 の再試行でまだ無いときは再 capture した先端）。直前の status が `failed` なら `failed_kind=null`。件名 `docs({feature}): implement phase start`。
  - launch（I.2.a）: 引数 `--tasks T...`（選んだタスク）、`--selection-extent N`、`--set-aside-failed T...`（記録の結果が `appended`）。書き込み集合は in_progress 部分（state が `in_flight` → status `in_progress` と branch）、failed 部分（`last_launched_line > N` かつ state が `failed` → status `failed` と branch）、set-aside-failed 部分（status `failed` だけ）。空なら書き込みも commit もしない。再試行は同じ N で導き直す。件名 `docs({feature}): launch {T1}, {T2}, …`（書き込み集合のすべてのタスク）。
  - wake（I.2.b の手順 3）: 既存のルールで `tasks.{T}.status` を merged / failed に、認められた逸脱パスを `tasks.{T}.files` に追記（既に載っているパスの再追記は何もしない）、`report-name-write-rejected:` の notes マーカーを、1 回の書き込みと 1 回の commit で行う。`--input` の文書は、報告の無いタスクごとの手順 1 の祖先・生存の検証結果（`queue-state.py` は git コマンドを実行しない）と、batch モードでは却下した逸脱の batch-audit.yaml のレコードも持ち、スクリプトはそれらを同じ書き込み・commit で書き、exit 4 の再試行の refresh 後に再適用する。件名 `docs({feature}): implement wake phase reconcile`。
  - routeback（I.2.c）: refresh 後の `queue-state.py` の実行から `routeback.reset_set` と `routeback.journal_lines` を使い、`create-plan=needs_update`、`implement=pending`、`failed_kind=null`、`tasks.{T}.notes`（報告の notes）、`tasks.{T}.status=pending`、`tasks.{T}.routeback_failed_journal_line`（クォートしない 10 進数）を書く。件名 `docs({feature}): implement route back to planning`。commit 成功後の worktree / branch の退避はオーケストレーターに残す。
  - gate-rejected: `implement=failed`、`failed_kind=decision`。件名 `docs({feature}): implement route-back gate rejected`。
  - abort: `implement=failed`。`failed_kind` は `--failed-kind` があればその値（制御文字と plan-path の検査は `decision` を渡す）、無ければスクリプト自身の `queue-state.py` の実行の `failure_policy.abort_failed_kind`（再試行では導き直す）。件名 `docs({feature}): implement phase aborted`。
  - complete（I.3）: `implement=completed`、`completed_at_commit` は capture した先端（再試行では再 capture した先端で、再試行の第 3 引数と等しい）。件名 `docs({feature}): implement phase completed`。
- **FR4:** 結果の文書。標準出力は JSON オブジェクト 1 つ `{committed, commit, retried, stop_reason}`。`committed` は bool。`commit` は新しい commit の SHA、または null（commit が無いとき。launch の書き込み集合が空のときと、`commit-docs.sh` の NOOP を含む）。`retried` は bool（exit 4 の再試行を行ったか）。`stop_reason` は成功時 null、それ以外は閉じた語彙の文字列（例: `second_exit4`、`unexpected_commit_exit`、`commit_failed`、`queue_state_failed`、`routeback_not_admissible`）。workflow.yaml・journal・入力ファイルから読んだテキストは決して出力しない。
- **FR5:** route-back の exit 4 を想定外とする扱いを引数で表す。`--on-exit4 retry|stop`（既定 `retry`）。`stop` では `commit-docs.sh` が 0 以外（4 を含む）で終わると再試行せず `stop_reason: unexpected_commit_exit` を返す。`--op routeback` は `--on-exit4 stop` を必須とし、他の op は `stop` を引数エラー（exit 2）として拒む。除外箇所はちょうど 1 つに保たれ、`commit-docs.sh` の RECOVERY CONTRACT ヘッダーと一致する。
- **FR6:** abort の終端 commit の例外を保つ。`--op abort` で 2 回目の exit 4 が出たときは、再適用した終端の書き込みを integration worktree に commit せずに残し、追加の reset はしない。その後は `skills/develop/SKILL.md` Step A の既存の再開時の破棄がそのまま適用される。他の op は、今の散文が定めていない reset や破棄の手順を足さない。
- **FR7:** phase-state.py upsert。`python3 em-workflow/scripts/phase-state.py upsert --file F --record J`（J はオーケストレーターが Write ツールで integration worktree の外に書いた JSON レコード文書のパス）。phase-state.md の「ID uniqueness and idempotency」に従い、packet / answer / worker_run / artifact / patch / classification のエントリを 1 つ upsert する。同じ ID・一致する内容は `{"result":"noop"}`。新しい ID、許可された worker_runs の status 遷移、`self_write_set` の一度だけの追加は `{"result":"written"}`。食い違う再記述（再回答された question_id、変わった `self_write_set`、表が許可しない遷移、異なる N 番目の classification エントリ）は `{"result":"protocol_error"}` で、ファイルには触らない。git 操作と commit は行わない。
- **FR8:** 検証の受け持ち。同一性・冪等性の判定（再記述の比較、worker_runs の遷移表、`self_write_set` の一度だけのルール、位置による classification）は `scripts/phase-state.py` だけが持つ。構造のスキーマ検証は `validate-worker-output.py --kind phase-state`（`validate_phase_state`）に残す。`phase-state.py` はそのモジュールを隣のファイルとしてパスで読み込み、書き込む前にメモリ上の候補文書に `validate_phase_state` を実行し、失敗したら何も書かず `protocol_error` を返す。`validate_phase_state` は、map キーで持つ answers のエントリが question_id を省いたときはキーから取り、オーケストレーターが開いたゲートの `packet_id: null` を受け入れるように直す（phase-state.md の answers のスキーマどおり）。`validate-worker-output.py` の既存の patch ID 重複検査（第 3 層の patch 検証）は変えない。計画にこの分担を書く。
- **FR9:** 散文の置き換え。`references/implement-phase.md` では、Branch & Worktree Model の exit 4 回復の項目（`--on-exit4 stop` の理由として route-back に到達しないことの証明を残す）と abort の終端 commit の例外（FR6 を引く）、Step I.1、I.2.a の launch-state の手順とその根拠、「Idiom split is transitional (NFR1)」の段落（削除）、I.2.a の exit 4 の段落、I.2.b の手順 2-3 の commit、I.2.c の route-back / rejected-path / abort / batch-abort の commit（batch-abort の「refresh ..., capture the tip」の順を capture を先に行う形にする）、制御文字と plan-path の abort の終端、Step I.3 をスクリプトの呼び出しに置き換える。`references/phase-state.md` では、冪等性のルールが `phase-state.py upsert` を引き、Phase-state の exit 4 回復を capture を先に行う形（capture、refresh、読み直してスクリプトで upsert、`base_revision` = capture した先端、1 回だけ再試行）にする。`skills/develop/SKILL.md` では、exit 4 の段落が implement フェーズの箇所でスクリプトを引き、route-back の除外を `--on-exit4 stop` で引く。そこに残る refresh だけの書き方は capture を先に行う形にする。
- **FR10:** workflow-schema.md との整合。`routeback_failed_journal_line` の Writer の段落で、オーケストレーターの書き込み手段として `scripts/workflow-transition.py --op routeback` を名指す。他のスクリプト、フック、worker の patch は引き続き書かない。意味・正規形・ライフサイクルは変えない。workflow-schema.md の他の意味は変えない。
- **FR11:** テストを先に書く。実装の前に、今の散文が定めるケース（FR2〜FR7 とエッジケース）を使い捨ての git リポジトリに対する unittest のテストにし、実行して失敗を確かめる。その後実装し、通ることを確かめる。アンカーが動く既存の文書固定テストは、散文の編集より先に更新し、失敗を確かめる。

### Non-Functional Requirements
- **NFR1 - 書き込み内容の意味:** 書き込み内容の意味は今の散文と変えず、`references/workflow-schema.md`（failed_kind のライフサイクル、completed_at_commit のルール R2、routeback_failed_journal_line の正規形）と一致させる。
- **NFR2 - workflow.yaml の行単位の編集:** `workflow-transition.py` は workflow.yaml を行単位で編集する。対象フィールド以外のバイトはすべて保ち（ファイル全体を再シリアライズしない）、結果は `hooks/queue_state_core.py` で読める（`workflow_has_unread_form` が false）。`queue-state.py` と同じく Python 標準ライブラリだけを使う。
- **NFR3 - 信頼できないテキストの受け渡し:** 信頼できないテキスト（実装者の報告の notes、逸脱パス、書き込み拒否のテキスト、回答）はコマンドラインに載せない。オーケストレーターが Write ツールで integration worktree の外に書いた JSON の入力ファイルを通してだけスクリプトに渡し、標準出力・標準エラーに出さない。
- **NFR4 - ガードとの両立:** 呼び出しは `python3 <plugin>/scripts/<name>.py ...` の形とし、`--batch` 実行で既存の PreToolUse ガード（destructive-guard、interpreter-mismatch-guard）に ask / deny されない。`git reset` / `git rev-parse` はスクリプトの中で実行する。
- **NFR5 - commit-docs.sh を変えない:** `commit-docs.sh` は変更しない。その RECOVERY CONTRACT ヘッダーの文面は `tests/test_tip_capture_idiom_uniformity.py` でバイト単位に固定されている。
- **NFR6 - version:** プラグインの version の変更は書かない。patch の引き上げは `.claude/rules/core-plugin-version-bump.md` に従い GitHub Actions に任せる。

## Implementation Approach

### Architecture

**System Architecture:**
```
┌──────────────────────────────────────────────┐
│ develop オーケストレーター                    │
│  （implement-phase.md / phase-state.md /      │
│    SKILL.md の手順）                          │
├──────────────────────────────────────────────┤
│ scripts/workflow-transition.py               │
│ scripts/phase-state.py upsert                │
├──────────────────────────────────────────────┤
│ scripts/queue-state.py / scripts/commit-docs.sh │
│ scripts/validate-worker-output.py            │
│  （validate_phase_state）                     │
├──────────────────────────────────────────────┤
│ git（integration worktree とブランチ）        │
│ workflow.yaml / phase-state/*.yaml           │
└──────────────────────────────────────────────┘
```

**Component Diagram:**
```
workflow-transition.py
  ├─ git rev-parse em-workflow/F/integration   （capture）
  ├─ git reset --hard em-workflow/F/integration（refresh）
  ├─ queue-state.py --feature F --project-root P
  ├─ workflow.yaml の行単位の書き込み
  └─ commit-docs.sh {iw} <件名> <capture した先端>

phase-state.py upsert
  ├─ phase-state の YAML の読み込み（PyYAML）
  ├─ 同一性・冪等性の判定
  ├─ validate-worker-output.py の validate_phase_state（隣のモジュールとしてパスで読み込む）
  └─ phase-state の YAML の書き込み（written のときだけ）
```

### Data Flow

```
オーケストレーター → workflow-transition.py → capture → refresh → queue-state.py
                                                 → 書き込み集合の導出 → workflow.yaml → commit-docs.sh
                   ← {committed, commit, retried, stop_reason}
                     （commit-docs.sh が exit 4 なら capture からやり直して 1 回だけ再試行。
                       --on-exit4 stop では再試行しない）

オーケストレーター → phase-state.py upsert（--file, --record）→ 判定 → validate_phase_state → 書き込み
                   ← {"result": "noop" | "written" | "protocol_error"}
```

### API Design

#### Command 1: workflow-transition.py

**Request:**
```
python3 em-workflow/scripts/workflow-transition.py
  --op start|launch|wake|routeback|gate-rejected|abort|complete
  --feature F
  --project-root P
  [--tasks T...]               # launch
  [--selection-extent N]       # launch
  [--set-aside-failed T...]    # launch
  [--input FILE]               # wake, routeback
  [--failed-kind KIND]         # abort のみ
  [--on-exit4 retry|stop]      # 既定 retry。routeback は stop 必須、他の op は stop 不可
```

**Response:**
```json
{
  "committed": true,
  "commit": "<新しい commit の SHA>",
  "retried": false,
  "stop_reason": null
}
```

**Error Response:**
- 引数エラー: 標準出力は空、exit 2。
- 停止: `stop_reason` に閉じた語彙の文字列（`second_exit4`、`unexpected_commit_exit`、`commit_failed`、`queue_state_failed`、`routeback_not_admissible` など）。

#### Command 2: phase-state.py upsert

**Request:**
```
python3 em-workflow/scripts/phase-state.py upsert --file F --record J
```

**Response:**
```json
{"result": "written"}
```

**Error Response:**
```json
{"result": "protocol_error"}
```

### Database Schema

該当なし。書き込む対象は既存の workflow.yaml（`references/workflow-schema.md`）と phase-state（`references/phase-state.md`）。

### Dependencies

**Internal Dependencies:**
- `scripts/queue-state.py`: 書き込み集合の元になる状態の判定（変更しない。スコープ外）
- `scripts/commit-docs.sh`: commit と exit 4 の判定（変更しない。NFR5）
- `scripts/validate-worker-output.py`: `validate_phase_state` による構造の検証（FR8 の修正を入れる）
- `hooks/queue_state_core.py`: 書き込み後の workflow.yaml を読めること（NFR2）

**External Dependencies:**
- Python 標準ライブラリ: `workflow-transition.py`（NFR2）
- PyYAML（プラグインの既存の実行時依存）: `phase-state.py` の phase-state の YAML の読み書き
- git: capture と refresh

### File Structure

```
em-workflow/
├── scripts/
│   ├── workflow-transition.py      # 新設（FR1〜FR6）
│   ├── phase-state.py              # 新設（FR7、FR8）
│   └── validate-worker-output.py   # validate_phase_state の修正（FR8）
├── references/
│   ├── implement-phase.md          # 散文の置き換え（FR9）
│   ├── phase-state.md              # 散文の置き換え（FR9）
│   └── workflow-schema.md          # routeback_failed_journal_line の Writer の段落（FR10）
└── skills/
    └── develop/
        └── SKILL.md                # exit 4 の段落（FR9）
tests/                              # FR11 のテスト
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/workflow-transition-script/**`
- `test-docs/workflow-transition-script/**`

`feature-docs/workflow-transition-script/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/workflow-transition-script/**` covers `test-docs/workflow-transition-script/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: phase-state upsert - 新しい ID は written、同じ ID・同じ内容は noop、食い違う内容は protocol_error。worker_runs の dispatched → completed は written、discarded_stale から何への遷移でも protocol_error。`self_write_set` は一度だけ追加でき、その後に違う値なら protocol_error。再回答は protocol_error。N 番目の classification エントリが同じなら noop、違えば protocol_error。upsert 後の `validate_phase_state` が失敗すると書き込まない。

### Integration Tests
- [ ] TS-2: 1 回目で commit が exit 0 - `committed` true、`retried` false、`stop_reason` null、`commit` はブランチの新しい HEAD。
- [ ] TS-3: 1 回の exit 4（capture とコミットロックの間にブランチが進んだ）- 再 capture・refresh・導き直しを行い、再試行が成功する。`retried` true。
- [ ] TS-4: 2 回の exit 4 - `stop_reason` は `second_exit4`。abort では終端の書き込みが worktree に commit されずに残る。
- [ ] TS-5: routeback で commit が exit 4（または 1 / 2 / 3）- 再試行せず `stop_reason` は `unexpected_commit_exit`。worktree / branch には触らない。
- [ ] TS-6: launch - in_progress 部分 / failed 部分（`last_launched_line` > extent、state failed）/ set-aside-failed 部分（status だけ、branch は無し）を 1 つの commit で書く。書き込み集合が空なら `committed` false、`commit` null、commit-docs を呼ばない。
- [ ] TS-7: launch の再試行 - 試行の間に失敗したタスクは in_progress 部分から failed 部分に移る。導き直した書き込み集合が空なら再試行の commit をしない。
- [ ] TS-8: wake - merged / failed の status、既に載っているパスへの files の追記は何もしない、notes マーカーを同じ commit で書く。
- [ ] TS-9: routeback - `reset_set` / `journal_lines` を queue-state から取る。`routeback_failed_journal_line` はクォートせずに書く。journal のイベントが無いタスクにはレコードを書かない。refresh 後に admissible が false なら書き込まず `stop_reason` は `routeback_not_admissible`。
- [ ] TS-10: gate-rejected は failed + decision を書く。`--failed-kind` 無しの abort は `abort_failed_kind` を使う（reset するタスクがすべて orphaned / stale-launched なら infra）。`--failed-kind decision` 付きなら decision。
- [ ] TS-11: start - `base_commit` は無いときだけ書く。直前の status が failed なら `failed_kind` をクリアする。
- [ ] TS-12: complete - `completed_at_commit` は、1 回目でも再試行でも `commit-docs.sh` の第 3 引数と等しい。
- [ ] TS-13: workflow.yaml の対象フィールド以外のバイトが変わらず、`queue_state_core` が結果を読める。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] 該当なし

### Edge Cases
- [ ] TS-14: routeback 以外の op での `--on-exit4 stop`、および stop 無しの routeback - exit 2、標準出力は空。
- [ ] TS-15: refresh はブランチ名を対象にする - capture の後にブランチが進む競合は exit 4 になり、ref が巻き戻ることはない。
- [ ] TS-16: `queue-state.py` の失敗 - `stop_reason` は `queue_state_failed`、書き込みも commit もしない。

### Performance Tests
- 該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** argparse は長いオプションだけ・`allow_abbrev=False`（FR1）。`--on-exit4` と op の組み合わせ違反は exit 2（FR5）。phase-state は書き込む前に `validate_phase_state` で検証する（FR8）。
- **Data Protection:** 信頼できないテキストはコマンドラインに載せず、integration worktree の外に書いた JSON の入力ファイルからだけ受け取り、標準出力・標準エラーに出さない（NFR3）。workflow.yaml・journal・入力ファイルから読んだテキストは結果に出さない（FR4）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| exit 2 | 引数エラー（`--on-exit4` の組み合わせ違反を含む） | - | 標準出力は空 |
| `second_exit4` | 再試行でも commit が exit 4 | - | `stop_reason` |
| `unexpected_commit_exit` | `--on-exit4 stop` で commit が 0 以外 | - | `stop_reason` |
| `commit_failed` | commit の失敗 | - | `stop_reason` |
| `queue_state_failed` | `queue-state.py` の失敗。書き込みも commit もしない | - | `stop_reason` |
| `routeback_not_admissible` | refresh 後に route back が認められない。何も書かない | - | `stop_reason` |
| `protocol_error` | upsert の食い違う再記述、または検証失敗。ファイルに触らない | - | `result` |

### Error Flow

```
commit-docs.sh が 0 以外
  → --on-exit4 stop: 再試行せず unexpected_commit_exit
  → exit 4 かつ 1 回目: capture からやり直して 1 回だけ再試行
  → exit 4 かつ 2 回目: second_exit4（abort は終端の書き込みを commit せずに残す）
```

## Performance Optimization

### Performance Goals
- 該当なし

### Optimization Strategies
- 該当なし

### Caching Strategy
- 該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] `python3 -m unittest discover -s tests` の全体が通る（AC6）

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## Assumptions

requirements-analyst が置いた前提（すべて取り消し可能）。

- A1: op の集合は、タスクが名指す 6 つに `start` を加える。タスクが Step I.1 の箇所を置き換え対象に挙げており、そこで base_commit / in_progress / failed_kind のクリアを書くため。
- A2: `--project-root P` を `--feature F` と並んで必須にする（`queue-state.py` が必要とし、worktree のパスもそこから導くため）。
- A3: wake と routeback は、報告から取る事実（報告の status、認められた逸脱パス、書き込み拒否のマーカー、notes）のために、オーケストレーターが書いた JSON の入力ファイル（`--input FILE`）を受け取る。`queue-state.py` はこれらを出せず、スクリプトの中の refresh はオーケストレーターが事前に書いたものを消すため。
- A4: `--failed-kind` を受け付けるのは abort だけ（制御文字と plan-path の経路は `decision` を渡す）。省いたときは、スクリプト自身の refresh 後の実行の `failure_policy.abort_failed_kind` を使う。gate-rejected は常に `decision` を書く。
- A5: routeback は refresh 後に `queue-state.py` を再実行し、それを「route back を認めた実行」として使う。もう認められない場合は何も書かず `stop_reason: routeback_not_admissible` を返す。
- A6: phase-state.py の `--record J` はインラインの JSON ではなく JSON ファイルのパスとする（self-write-digest.py の入力文書の型、ルール R1 Means に倣う）。phase-state の YAML の読み書きには PyYAML（プラグインの既存の実行時依存）を使う。
- A7: upsert での artifact の同一性は `(path, produced_by)`。classification の同一性はリスト上の位置（レコードが index を持つ）。`spec_change` と `resolved_input_cache` は upsert の対象外（丸ごと置き換え／導出キャッシュ）。
- A8: SKILL.md の Step B の文書 commit と、verify / retrospect の commit は workflow-transition.py の op にしない。そこで変わるのは exit 4 の段落の書き方と除外の参照だけ。
- A9: start の exit 4 の再試行で、`base_commit` がまだ無いときは再 capture した先端を取る（complete の completed_at_commit のルールと同じ）。
- A10: `commit-docs.sh` は変えない。その RECOVERY CONTRACT ヘッダーは正しいまま（除外箇所は 1 つ）で、既存のテストでバイト単位に固定されている。
- A11: wake の `--input` の JSON 文書には、手順 1 の祖先・生存の検証結果と、batch の却下した逸脱の audit レコードも載せる。スクリプトの中の refresh が、そうしないとそれらを消すか分類できなくなるため。
- A12: phase-state.py は書く前に候補を検証し、`validate_phase_state` を phase-state.md の map キーの answers（question_id をキーから取る、packet_id null を許す）を受け入れるように直す。修正前の検証器は既存の phase-state ファイルの多くを拒むため。

## Implementation Phases (if applicable)

該当なし（作業の順序は FR11 のとおり）。

## References

- 要件定義書: `feature-docs/workflow-transition-script/REQUIREMENTS.md`
- implement フェーズの手順: `em-workflow/references/implement-phase.md`
- phase-state のスキーマ: `em-workflow/references/phase-state.md`
- workflow.yaml のスキーマ: `em-workflow/references/workflow-schema.md`
- develop スキル: `em-workflow/skills/develop/SKILL.md`
