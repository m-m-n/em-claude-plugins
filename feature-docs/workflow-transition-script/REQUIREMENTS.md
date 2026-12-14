---
title: "workflow-transition-script"
created_date: 2026-12-13
status: draft
---

# workflow-transition-script - 要件定義書

## 1. 概要

### 1.1 背景
em-workflow develop の implement フェーズでは、「先端の capture → refresh → workflow.yaml の書き込み → `commit-docs.sh` → exit 4 のときだけ 1 回再試行」という同じ手順が、散文で 7 箇所以上に書かれている。phase-state の ID の一意性・冪等な upsert のルールと、それを使う phase-state の exit 4 回復も、同じように散文で書かれている。呼び出し箇所には、capture を先に行う書き方と refresh を先に行う書き方が移行途中のまま混在している。

### 1.2 目的
- capture → refresh → workflow.yaml の書き込み → `commit-docs.sh` → exit 4 時の 1 回の再試行までの手順を、1 本のスクリプト（`scripts/workflow-transition.py`）に置き換える。
- phase-state の ID の一意性・冪等な upsert のルールと、phase-state の exit 4 回復でのその利用を、1 本のスクリプト（`scripts/phase-state.py upsert`）に置き換える。
- すべての呼び出し箇所を capture を先に行う形に揃え、2 つの書き方が混在する状態をなくす。

### 1.3 スコープ
- 対象:
  - `em-workflow/scripts/workflow-transition.py` の新設
  - `em-workflow/scripts/phase-state.py`（`upsert` サブコマンド）の新設
  - `em-workflow/scripts/validate-worker-output.py` の `validate_phase_state` の修正（FR8）
  - `references/implement-phase.md`、`references/phase-state.md`、`skills/develop/SKILL.md`、`references/workflow-schema.md` の該当箇所の書き換え（FR9、FR10）
  - 上記のテスト（FR11）
- 対象外:
  - 状態の判定（`queue-state.py`）
  - `commit-docs.sh`（変更しない。NFR5）
  - `skills/develop/SKILL.md` の Step B の文書 commit と、verify / retrospect の commit の op 化（A8）

## 2. ビジネス要件

### 2.1 ビジネス目標
- 散文で 7 箇所以上に書かれている implement フェーズの遷移・commit 手順を、1 本のスクリプトに置き換える。
- phase-state の冪等な upsert のルールを、1 本のスクリプトに置き換える。
- すべての呼び出し箇所を capture を先に行う形に揃える。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| develop オーケストレーター | implement フェーズの状態遷移と phase-state の書き込みで、2 本のスクリプトを呼び出す |

### 2.3 期待される効果
- 同じ手順の記述が、スクリプトの呼び出しに置き換わる。
- 移行途中の 2 つの書き方が、capture を先に行う形の 1 つに揃う。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | implement フェーズの状態遷移を記録して commit する | develop オーケストレーター | 高 |
| UC02 | phase-state にレコードを upsert する | develop オーケストレーター | 高 |

### 3.2 ユースケース詳細

#### UC01: implement フェーズの状態遷移を記録して commit する

**アクター**: develop オーケストレーター

**事前条件**:
- integration worktree `{project_root}/.claude/worktrees/em-workflow/{feature}/integration` と、ブランチ `em-workflow/{feature}/integration` がある。
- wake / routeback で実装者の報告から取る事実は、オーケストレーターが Write ツールで integration worktree の外に JSON の入力ファイルとして書いてある（A3、A11）。

**基本フロー**:
1. オーケストレーターが `python3 em-workflow/scripts/workflow-transition.py --op {op} --feature F --project-root P [op ごとの引数]` を実行する。
2. スクリプトがブランチ ref から先端を capture し、ブランチ名で refresh する。
3. スクリプトが refresh 後のツリーで `queue-state.py` を実行し、その出力と op の引数から書き込み集合を導く。
4. スクリプトが workflow.yaml を書き、`commit-docs.sh` で commit する。
5. スクリプトが `{committed, commit, retried, stop_reason}` を 1 つの JSON として標準出力に返す。

**代替フロー**:
- commit が exit 4 を返した（routeback 以外）: capture・refresh・`queue-state.py` をやり直し、書き込み集合を導き直して 1 回だけ再試行する。2 回目も exit 4 なら `stop_reason` を立てて止まる。
- routeback（`--on-exit4 stop`）: commit が 0 以外で終わると、再試行せず `stop_reason: unexpected_commit_exit` で止まる。
- launch の書き込み集合が空: 書き込みも commit もしない。
- 引数エラー: 標準出力を空のまま exit 2 で終わる。

**事後条件**:
- 成功時は、書き込み集合が 1 つの commit としてブランチに乗っている。

#### UC02: phase-state にレコードを upsert する

**アクター**: develop オーケストレーター

**事前条件**:
- オーケストレーターが Write ツールで integration worktree の外にレコードの JSON ファイルを書いてある。

**基本フロー**:
1. オーケストレーターが `python3 em-workflow/scripts/phase-state.py upsert --file F --record J` を実行する。
2. スクリプトが phase-state.md の「ID uniqueness and idempotency」に従ってレコードを照合する。
3. スクリプトが書き込み候補を `validate_phase_state` で検証してから書く。
4. スクリプトが `{"result": "noop" | "written" | "protocol_error"}` を返す。

**代替フロー**:
- 同じ ID・同じ内容: 何もせず `noop` を返す。
- 内容が食い違う再記述、または検証に失敗: ファイルに触らず `protocol_error` を返す。

**事後条件**:
- `written` のときだけファイルが更新されている。git 操作と commit は行わない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | workflow-transition.py の CLI | op・feature・project root を受け取る CLI と終了コード | 高 |
| FR2 | 固定された遷移の順序 | capture → refresh → queue-state → 書き込み集合の導出 → 書き込み → commit、exit 4 時の 1 回の再試行 | 高 |
| FR3 | op ごとの書き込み集合 | 意味と commit の件名を変えない op ごとの書き込み | 高 |
| FR4 | 結果の文書 | `{committed, commit, retried, stop_reason}` | 高 |
| FR5 | route-back の exit 4 を想定外とする扱いを引数で表す | `--on-exit4 retry\|stop` | 高 |
| FR6 | abort の終端 commit の例外を保つ | 2 回目の exit 4 で書き込みを commit せずに残す | 高 |
| FR7 | phase-state.py upsert | noop / written / protocol_error を返す冪等な upsert | 高 |
| FR8 | 検証の受け持ち | 同一性・冪等性の判定と構造の検証の分担 | 高 |
| FR9 | 散文の置き換え | implement-phase.md・phase-state.md・SKILL.md の該当箇所をスクリプト呼び出しに置き換える | 高 |
| FR10 | workflow-schema.md との整合 | `routeback_failed_journal_line` の書き手の段落を更新する | 高 |
| FR11 | テストを先に書く | 散文が定めるケースを先にテストにし、失敗を確かめてから実装する | 高 |

### 4.2 機能詳細

#### FR1: workflow-transition.py の CLI

**説明**: `python3 em-workflow/scripts/workflow-transition.py --op start|launch|wake|routeback|gate-rejected|abort|complete --feature F --project-root P [op ごとの引数]`。長いオプションだけを受け付け、argparse は `allow_abbrev=False` とする。終了コードは `queue-state.py` に合わせる。

**入力**:
- `--op`: 文字列 - `start` / `launch` / `wake` / `routeback` / `gate-rejected` / `abort` / `complete` のいずれか（`start` を含む 7 つ。A1）
- `--feature`: 文字列 - フィーチャー名 F
- `--project-root`: パス - P（必須。A2）
- op ごとの引数: `--tasks`、`--selection-extent`、`--set-aside-failed`、`--failed-kind`、`--on-exit4`、`--input`（FR3、FR5、A3、A4）

**出力**:
- 終了コード 0: 標準出力に JSON の結果がちょうど 1 つある。
- 引数エラー: 標準出力を空のまま exit 2。

**ビジネスルール**:
- integration worktree は `P/.claude/worktrees/em-workflow/F/integration` として導く。
- ブランチはリテラルの `em-workflow/F/integration` とする。

#### FR2: 固定された遷移の順序

**説明**: どの op も次の順で動く。

1. ブランチ ref から先端を capture する（`git -C {iw} rev-parse em-workflow/F/integration`。HEAD は使わない）。
2. refresh する（`git -C {iw} reset --hard em-workflow/F/integration`。capture した SHA ではなくブランチ名を使う）。
3. refresh 後のツリーで `queue-state.py` を同じ `--feature` / `--project-root` で実行する。
4. その出力と op の引数から、op の書き込み集合を導く。
5. workflow.yaml を書く。
6. `commit-docs.sh {iw} <op の件名> <capture した先端>` を実行する。

**処理フロー**:
```mermaid
flowchart TD
    A[capture] --> B[refresh]
    B --> C[queue-state.py]
    C --> D[書き込み集合の導出]
    D --> E[workflow.yaml の書き込み]
    E --> F[commit-docs.sh]
    F --> G{終了コード}
    G -->|0| H[成功]
    G -->|4 かつ 1 回目 かつ routeback 以外| A
    G -->|4 かつ 2 回目| I[stop_reason: second_exit4]
```

**ビジネスルール**:
- commit が exit 4 を返したとき（routeback を除く。FR5）、再 capture・refresh・`queue-state.py` の再実行を行い、書き込み集合を元から導き直し（古い差分を再生しない）、書き直してから `commit-docs.sh` を 1 回だけ再試行する。
- 2 回目の exit 4 では `stop_reason` を立てて止まる。

#### FR3: op ごとの書き込み集合（意味・commit の件名は変えない）

**説明**: op ごとに次を書く。

- **start**（Step I.1）: `implement.status=in_progress`。`base_commit` は無いときだけ capture した先端を書く（resume / rework の再入時は保つ）。直前の status が `failed` のときは `failed_kind=null`。件名 `docs({feature}): implement phase start`。exit 4 の再試行で `base_commit` がまだ無いときは、再 capture した先端を取る（A9）。
- **launch**（I.2.a）: 引数は `--tasks T...`（選んだタスク）、`--selection-extent N`、`--set-aside-failed T...`（記録の結果が `appended`）。書き込み集合は次の 3 つ。
  - in_progress 部分: state が `in_flight` → status `in_progress` と branch
  - failed 部分: `last_launched_line > N` かつ state が `failed` → status `failed` と branch
  - set-aside-failed 部分: status `failed` だけ
  - 書き込み集合が空なら書き込みも commit もしない。再試行では同じ N で導き直す。件名 `docs({feature}): launch {T1}, {T2}, …`（書き込み集合のすべてのタスクを並べる）。
- **wake**（I.2.b の手順 3）: 既存のルールに従って `tasks.{T}.status` を merged / failed に書く。認められた逸脱パスを `tasks.{T}.files` に追記する（既に載っているパスを再度認めても何もしない）。`report-name-write-rejected:` の notes マーカーを書く。これらを 1 回の書き込みと 1 回の commit で行う。件名 `docs({feature}): implement wake phase reconcile`。
  - `--input` の文書には、報告の無いタスクごとの手順 1 の祖先・生存の検証結果（`queue-state.py` は git コマンドを実行しない）と、batch モードでは却下した逸脱の batch-audit.yaml のレコードも載せる。スクリプトはそれらを同じ書き込み・commit で書き、exit 4 の再試行の refresh 後に再適用する（A11）。
- **routeback**（I.2.c）: refresh 後の `queue-state.py` の実行から `routeback.reset_set` と `routeback.journal_lines` を使い、`create-plan=needs_update`、`implement=pending`、`failed_kind=null`、`tasks.{T}.notes`（報告の notes）、`tasks.{T}.status=pending`、`tasks.{T}.routeback_failed_journal_line`（クォートしない 10 進数）を書く。件名 `docs({feature}): implement route back to planning`。commit 成功後の worktree / branch の退避はオーケストレーターに残す。
  - refresh 後の `queue-state.py` の実行を「route back を認めた実行」として使う。もう認められない場合は何も書かず `stop_reason: routeback_not_admissible` を返す（A5）。
- **gate-rejected**: `implement=failed`、`failed_kind=decision`。件名 `docs({feature}): implement route-back gate rejected`。
- **abort**: `implement=failed`。`failed_kind` は `--failed-kind` があればその値（制御文字と plan-path の検査は `decision` を渡す）、無ければスクリプト自身の `queue-state.py` の実行の `failure_policy.abort_failed_kind`（再試行では導き直す）。件名 `docs({feature}): implement phase aborted`。
- **complete**（I.3）: `implement=completed`、`completed_at_commit` は capture した先端（再試行では再 capture した先端で、再試行の第 3 引数と等しい）。件名 `docs({feature}): implement phase completed`。

**ビジネスルール**:
- `--failed-kind` を受け付けるのは abort だけ。gate-rejected は常に `decision` を書く（A4）。
- wake と routeback は、報告から取る事実（報告の status、認められた逸脱パス、書き込み拒否のマーカー、notes）を、オーケストレーターが書いた JSON の入力ファイル（`--input FILE`）から受け取る（A3）。

#### FR4: 結果の文書

**説明**: 標準出力は JSON オブジェクト 1 つ `{committed, commit, retried, stop_reason}`。

**出力**:
- `committed`: bool
- `commit`: 新しい commit の SHA、または null（commit が無いとき。launch の書き込み集合が空のときと、`commit-docs.sh` の NOOP を含む）
- `retried`: bool - exit 4 の再試行を行ったか
- `stop_reason`: 成功時は null。それ以外は閉じた語彙の文字列（例: `second_exit4`、`unexpected_commit_exit`、`commit_failed`、`queue_state_failed`、`routeback_not_admissible`）

**ビジネスルール**:
- workflow.yaml・journal・入力ファイルから読んだテキストは決して出力しない。

#### FR5: route-back の exit 4 を想定外とする扱いを引数で表す

**説明**: `--on-exit4 retry|stop`（既定は `retry`）。

**ビジネスルール**:
- `stop`: `commit-docs.sh` が 0 以外（4 を含む）で終わると、再試行せず `stop_reason: unexpected_commit_exit` を返す。
- `--op routeback` は `--on-exit4 stop` を必須とする。他の op は `stop` を引数エラー（exit 2）として拒む。
- これにより、除外箇所はちょうど 1 つに保たれ、`commit-docs.sh` の RECOVERY CONTRACT ヘッダーと一致する。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| `--on-exit4` | routeback では `stop` 必須、他の op では `stop` 不可 | 標準出力は空、exit 2 |

#### FR6: abort の終端 commit の例外を保つ

**説明**: `--op abort` で 2 回目の exit 4 が出たときは、再適用した終端の書き込みを integration worktree に commit せずに残し、追加の reset はしない。その後は `skills/develop/SKILL.md` Step A の既存の再開時の破棄がそのまま適用される。

**ビジネスルール**:
- 他の op は、今の散文が定めていない reset や破棄の手順を足さない。

#### FR7: phase-state.py upsert

**説明**: `python3 em-workflow/scripts/phase-state.py upsert --file F --record J`。J はオーケストレーターが Write ツールで integration worktree の外に書いた JSON レコード文書のパス（インラインの JSON ではない。A6）。phase-state.md の「ID uniqueness and idempotency」に従い、packet / answer / worker_run / artifact / patch / classification のエントリを 1 つ upsert する。

**入力**:
- `--file`: パス - phase-state の YAML ファイル
- `--record`: パス - JSON のレコード文書

**出力**:
- `{"result": "noop" | "written" | "protocol_error"}`

**ビジネスルール**:
- 同じ ID・一致する内容 → `noop`。
- 新しい ID、許可された worker_runs の status 遷移、`self_write_set` の一度だけの追加 → `written`。
- 食い違う再記述（再回答された question_id、変わった `self_write_set`、表が許可しない遷移、異なる N 番目の classification エントリ）→ `protocol_error`。ファイルには触らない。
- git 操作と commit は行わない。
- artifact の同一性は `(path, produced_by)`、classification の同一性はリスト上の位置（レコードが index を持つ）。`spec_change` と `resolved_input_cache` は upsert の対象外（丸ごと置き換え／導出キャッシュ）（A7）。
- phase-state の YAML の読み書きには PyYAML（プラグインの既存の実行時依存）を使う（A6）。

#### FR8: 検証の受け持ち

**説明**:
- 同一性・冪等性の判定（再記述の比較、worker_runs の遷移表、`self_write_set` の一度だけのルール、位置による classification）は `scripts/phase-state.py` だけが持つ。
- 構造のスキーマ検証は `validate-worker-output.py --kind phase-state`（`validate_phase_state`）に残す。
- `phase-state.py` はそのモジュールを隣のファイルとしてパスで読み込み、書き込む前にメモリ上の候補文書に `validate_phase_state` を実行する。失敗したら何も書かず `protocol_error` を返す（A12）。
- `validate_phase_state` を修正し、map キーで持つ answers のエントリが question_id を省いたときはキーから取り、オーケストレーターが開いたゲートの `packet_id: null` を受け入れる（phase-state.md の answers のスキーマどおり）（A12）。
- `validate-worker-output.py` の既存の patch ID 重複検査（第 3 層の patch 検証）は変えない。
- 計画（IMPLEMENTATION.md）にこの分担を書く。

#### FR9: 散文の置き換え

**説明**:
- `references/implement-phase.md` で次をスクリプトの呼び出しに置き換える。
  - Branch & Worktree Model の exit 4 回復の項目（`--on-exit4 stop` の理由として route-back に到達しないことの証明を残す）と、abort の終端 commit の例外（FR6 を引く）
  - Step I.1
  - I.2.a の launch-state の手順とその根拠。「Idiom split is transitional (NFR1)」の段落は削除する
  - I.2.a の exit 4 の段落
  - I.2.b の手順 2-3 の commit
  - I.2.c の route-back / rejected-path / abort / batch-abort の commit（batch-abort の「refresh ..., capture the tip」の順を capture を先に行う形にする）
  - 制御文字と plan-path の abort の終端
  - Step I.3
- `references/phase-state.md` で次を置き換える。
  - 冪等性のルールは `phase-state.py upsert` を引く。
  - Phase-state の exit 4 回復を capture を先に行う形にする（capture、refresh、読み直してスクリプトで upsert、`base_revision` = capture した先端、1 回だけ再試行）。
- `skills/develop/SKILL.md` で次を置き換える。
  - exit 4 の段落は、implement フェーズの箇所でスクリプトを引き、route-back の除外を `--on-exit4 stop` で引く。
  - そこに残る refresh だけの書き方は、capture を先に行う形にする。
- Step B の文書 commit と、verify / retrospect の commit は op にしない。変えるのは exit 4 の段落の書き方と除外の参照だけ（A8）。

#### FR10: workflow-schema.md との整合

**説明**: `routeback_failed_journal_line` の Writer の段落で、オーケストレーターの書き込み手段として `scripts/workflow-transition.py --op routeback` を名指す。

**ビジネスルール**:
- 他のスクリプト、フック、worker の patch は引き続き書かない。
- 意味・正規形・ライフサイクルは変えない。
- workflow-schema.md の他の意味は変えない。

#### FR11: テストを先に書く

**説明**:
- 実装の前に、今の散文が定めるケース（FR2〜FR7 とエッジケース）を、使い捨ての git リポジトリに対する unittest のテストにし、実行して失敗することを確かめる。その後実装し、通ることを確かめる。
- アンカーが動く既存の文書固定テストは、散文の編集より先に更新し、失敗することを確かめる。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 引数エラー | 不正な引数、`--on-exit4` の組み合わせ違反 | 標準出力は空、exit 2 |
| `second_exit4` | 再試行でも exit 4 | 止まる（abort は書き込みを commit せずに残す） |
| `unexpected_commit_exit` | `--on-exit4 stop` で commit が 0 以外 | 再試行せず止まる |
| `queue_state_failed` | `queue-state.py` の失敗 | 書き込みも commit もしない |
| `routeback_not_admissible` | refresh 後に route back が認められない | 何も書かない |
| `protocol_error`（upsert） | 食い違う再記述、検証失敗 | ファイルに触らない |

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 認証: 該当なし
- 認可: 該当なし
- データ保護: 信頼できないテキスト（実装者の報告の notes、逸脱パス、書き込み拒否のテキスト、回答）はコマンドラインに載せない。オーケストレーターが Write ツールで integration worktree の外に書いた JSON の入力ファイルを通してだけスクリプトに渡し、標準出力・標準エラーに出さない（NFR3）。
- 入力検証: FR1 の引数検証、FR5 の `--on-exit4` の組み合わせ検証、FR8 の書き込み前の `validate_phase_state`。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- 書き込み内容の意味は今の散文と変えず、`references/workflow-schema.md`（failed_kind のライフサイクル、completed_at_commit のルール R2、routeback_failed_journal_line の正規形）と一致させる（NFR1）。
- `workflow-transition.py` は workflow.yaml を行単位で編集する。対象フィールド以外のバイトはすべて保つ（ファイル全体を再シリアライズしない）。結果は `hooks/queue_state_core.py` で読める（`workflow_has_unread_form` が false）。`queue-state.py` と同じく Python 標準ライブラリだけを使う（NFR2）。
- 呼び出しは `python3 <plugin>/scripts/<name>.py ...` の形とし、`--batch` 実行で既存の PreToolUse ガード（destructive-guard、interpreter-mismatch-guard）に ask / deny されない。`git reset` / `git rev-parse` はスクリプトの中で実行する（NFR4）。
- `commit-docs.sh` は変更しない。その RECOVERY CONTRACT ヘッダーの文面は `tests/test_tip_capture_idiom_uniformity.py` でバイト単位に固定されている（NFR5、A10）。
- プラグインの version の変更は書かない。patch の引き上げは `.claude/rules/core-plugin-version-bump.md` に従い GitHub Actions に任せる（NFR6）。

### 5.5 互換性要件
- 該当なし

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（画面・見た目の変更は無い）

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
新しいデータモデルは無い。書き込む対象は既存の workflow.yaml（`references/workflow-schema.md`）と phase-state（`references/phase-state.md`）。

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 結果の文書 | `committed` | bool | ○ | commit したか |
| 結果の文書 | `commit` | string / null | ○ | 新しい commit の SHA |
| 結果の文書 | `retried` | bool | ○ | exit 4 の再試行を行ったか |
| 結果の文書 | `stop_reason` | string / null | ○ | 閉じた語彙の停止理由 |
| upsert の結果 | `result` | string | ○ | `noop` / `written` / `protocol_error` |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| `queue-state.py` | 子プロセスとして実行 | 状態の判定結果（書き込み集合の元） |
| `commit-docs.sh` | 子プロセスとして実行 | integration worktree、件名、capture した先端 |
| git | 子プロセスとして実行 | `rev-parse`、`reset --hard` |
| `validate-worker-output.py` | 隣のモジュールとしてパスで読み込む | `validate_phase_state` |

### 8.2 API仕様要件
FR1、FR4、FR5、FR7 のとおり。

## 9. 制約条件

### 9.1 技術的制約
- 書き込み内容の意味を変えない。`references/workflow-schema.md` と食い違わせない（NFR1）。
- `workflow-transition.py` は Python 標準ライブラリだけを使う（NFR2）。
- `commit-docs.sh` は変更しない（NFR5）。

### 9.2 ビジネス上の制約
- プラグインの version の変更は書かない（NFR6）。

### 9.3 スケジュール制約
- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/workflow-transition-script/**`
- `test-docs/workflow-transition-script/**`

`feature-docs/workflow-transition-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/workflow-transition-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/workflow-transition-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 変更前の `validate_phase_state` が phase-state.md の map キーの answers を受け付けず、既存の phase-state ファイルの多くを拒む | 高 | FR8 のとおり `validate_phase_state` を修正する（A12） |
| refresh がスクリプトの中で走ると、オーケストレーターが事前に書いた内容が消える | 高 | 報告から取る事実と検証結果を `--input` の JSON で渡し、再試行の refresh 後に再適用する（A3、A11） |

### 10.2 ビジネスリスク
| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| 該当なし | - | - | - |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `workflow-transition.py` が 7 つの op のそれぞれで capture → refresh → queue-state → 書き込み → commit を行い、`{committed, commit, retried, stop_reason}` を返す。
- [ ] AC2: 書き込み集合は `queue-state.py` の出力から導く。散文が実装者の報告から事実を取る箇所は、op の引数とオーケストレーターの入力ファイルを加える。
- [ ] AC3: `--on-exit4 stop` は routeback で必須、他の op では拒否され、0 以外の commit の終了を再試行しない停止にする。
- [ ] AC4: `phase-state.py upsert` が冪等性のルールに従って noop / written / protocol_error を返し、noop と protocol_error ではファイルに触らない。
- [ ] AC5: implement-phase.md / phase-state.md / SKILL.md の名指しした箇所がスクリプトを呼ぶ。「Idiom split is transitional」の段落が無くなり、refresh してから capture する書き方が残っていない（batch-abort の段落と phase-state の exit 4 回復を含む）。
- [ ] AC6: 散文が定めるケースのテストがあり、実装前に失敗を確かめてあり、実装後に `python3 -m unittest discover -s tests` の全体が通る。
- [ ] AC7: 計画に、phase-state のどの検査をどの検証器が持つかが書いてある（FR8）。

### 11.2 KPI
| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| 該当なし | - | - |

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 1 回目で exit 0 の commit、op ごとの書き込み集合（start / launch / wake / routeback / gate-rejected / abort / complete）、upsert の noop / written、対象フィールド以外のバイトの保持（SPEC.md の TS-1、TS-2、TS-6、TS-8〜TS-13）
- [ ] 異常系: exit 4 の 1 回の再試行と 2 回目の停止、routeback の想定外の commit 終了、route back が認められなくなった場合、capture 後にブランチが進む競合、`queue-state.py` の失敗、upsert の protocol_error（SPEC.md の TS-1、TS-3〜TS-5、TS-9、TS-15、TS-16）
- [ ] 境界値: launch の書き込み集合が空、再試行で導き直した書き込み集合が空、既に載っている files パスの再追記、`--on-exit4` の組み合わせ違反（SPEC.md の TS-6〜TS-8、TS-14）
- [ ] セキュリティ: 該当なし
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| capture | ブランチ ref `em-workflow/F/integration` から先端の SHA を取ること（`git rev-parse`。HEAD は使わない） |
| refresh | integration worktree をブランチ名に `git reset --hard` すること（capture した SHA ではない） |
| 書き込み集合 | op が workflow.yaml に書くフィールドの集合。`queue-state.py` の出力と op の引数から導く |
| exit 4 | `commit-docs.sh` の終了コード。capture とコミットロックの間にブランチが進んだときに返る |
| capture を先に行う形 | capture → refresh の順で行う書き方 |
| upsert | phase-state のエントリを ID で照合し、無ければ追加、同じなら何もしない操作 |

## 14. 確認事項

### 14.1 確認済み事項
requirements-analyst が置いた前提（すべて取り消し可能）。

- [x] A1: op の集合は、タスクが名指す 6 つに `start` を加える。タスクが Step I.1 の箇所を置き換え対象に挙げており、そこで base_commit / in_progress / failed_kind のクリアを書くため。
- [x] A2: `--project-root P` を `--feature F` と並んで必須にする（`queue-state.py` が必要とし、worktree のパスもそこから導くため）。
- [x] A3: wake と routeback は、報告から取る事実（報告の status、認められた逸脱パス、書き込み拒否のマーカー、notes）のために、オーケストレーターが書いた JSON の入力ファイル（`--input FILE`）を受け取る。`queue-state.py` はこれらを出せず、スクリプトの中の refresh はオーケストレーターが事前に書いたものを消すため。
- [x] A4: `--failed-kind` を受け付けるのは abort だけ（制御文字と plan-path の経路は `decision` を渡す）。省いたときは、スクリプト自身の refresh 後の実行の `failure_policy.abort_failed_kind` を使う。gate-rejected は常に `decision` を書く。
- [x] A5: routeback は refresh 後に `queue-state.py` を再実行し、それを「route back を認めた実行」として使う。もう認められない場合は何も書かず `stop_reason: routeback_not_admissible` を返す。
- [x] A6: phase-state.py の `--record J` はインラインの JSON ではなく JSON ファイルのパスとする（self-write-digest.py の入力文書の型、ルール R1 Means に倣う）。phase-state の YAML の読み書きには PyYAML（プラグインの既存の実行時依存）を使う。
- [x] A7: upsert での artifact の同一性は `(path, produced_by)`。classification の同一性はリスト上の位置（レコードが index を持つ）。`spec_change` と `resolved_input_cache` は upsert の対象外（丸ごと置き換え／導出キャッシュ）。
- [x] A8: SKILL.md の Step B の文書 commit と、verify / retrospect の commit は workflow-transition.py の op にしない。そこで変わるのは exit 4 の段落の書き方と除外の参照だけ。
- [x] A9: start の exit 4 の再試行で、`base_commit` がまだ無いときは再 capture した先端を取る（complete の completed_at_commit のルールと同じ）。
- [x] A10: `commit-docs.sh` は変えない。その RECOVERY CONTRACT ヘッダーは正しいまま（除外箇所は 1 つ）で、既存のテストでバイト単位に固定されている。
- [x] A11: wake の `--input` の JSON 文書には、手順 1 の祖先・生存の検証結果と、batch の却下した逸脱の audit レコードも載せる。スクリプトの中の refresh が、そうしないとそれらを消すか分類できなくなるため。
- [x] A12: phase-state.py は書く前に候補を検証し、`validate_phase_state` を phase-state.md の map キーの answers（question_id をキーから取る、packet_id null を許す）を受け入れるように直す。修正前の検証器は既存の phase-state ファイルの多くを拒むため。

### 14.2 未確認・保留事項
- なし

## 15. 参考資料

- `references/implement-phase.md`: 置き換え対象の散文
- `references/phase-state.md`: ID の一意性と冪等性、phase-state の exit 4 回復
- `references/workflow-schema.md`: workflow.yaml のスキーマ
- `skills/develop/SKILL.md`: exit 4 の段落
- `scripts/commit-docs.sh`: RECOVERY CONTRACT ヘッダー
- `scripts/queue-state.py`: 状態の判定
- `scripts/validate-worker-output.py`: `validate_phase_state`
