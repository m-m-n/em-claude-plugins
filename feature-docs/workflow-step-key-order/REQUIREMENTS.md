---
title: "workflow-step-key-order"
created_date: 2026-12-21
status: draft
---

# workflow-step-key-order - 要件定義書

## 1. 概要

### 1.1 背景
`workflow.yaml` の `workflow` リストで、step entry が `id:` 以外のキーから始まっていると、`workflow-transition.py --op start` が `write_failed` で止まり、implement フェーズが始まらない。報告された形は、create-spec・design・create-plan の各 step のキーがアルファベット順に並び、それぞれ `- artifacts:` から始まるものである。

### 1.2 目的
- 先頭のキーが `id:` でない step entry を持つ `workflow.yaml`（報告された形を含む）でも、`workflow-transition.py --op start` が通り、`write_failed` で止まらずに implement フェーズが始まる。
- この不具合の再発をテストで検出できる。

### 1.3 スコープ
- 対象: `em-workflow/scripts/workflow-transition.py` とそのテスト。
- 対象外: create-spec フェーズの文書（`references/phases/create-spec-phase.md` の 11 節、`references/workflow-schema.md`）、`em-workflow/hooks/queue_state_core.py`。書き手側にキーの並び順のルールは足さない。

## 2. ビジネス要件

### 2.1 ビジネス目標
- 先頭のキーが `id:` でない workflow step entry を持つ `workflow.yaml`（報告された形: create-spec・design・create-plan の step のキーがアルファベット順で、それぞれ `- artifacts:` から始まる）が `workflow-transition.py --op start` を通り、`write_failed` で止まらずに implement フェーズが始まる。
- この不具合の再発をテストで検出できる。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| `workflow-transition.py` の呼び出し元 | `workflow.yaml` に対して `--op start` などの op を実行する |

### 2.3 期待される効果
- 報告された形の `workflow.yaml` で implement フェーズが始まる。
- 同じ不具合が再発したとき、テストが失敗して検出できる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | キーがアルファベット順の step を含む `workflow.yaml` で implement を開始する | `workflow-transition.py` の呼び出し元 | - |

### 3.2 ユースケース詳細

#### UC01: キーがアルファベット順の step を含む `workflow.yaml` で implement を開始する

**アクター**: `workflow-transition.py` の呼び出し元

**事前条件**:
- `workflow.yaml` の create-spec・design・create-plan の step が `- artifacts:` から始まり（キーはアルファベット順）、implement の step が `- id: implement` から始まる。

**基本フロー**:
1. 呼び出し元が `workflow-transition.py --op start` を実行する。
2. `workflow-transition.py` が各 step entry を、直下の `id` キーがどの行にあっても識別する。
3. implement の step を `status: in_progress` にし、`base_commit` が無いか null のときは `base_commit: <取得した tip>` を設定してコミットする。

**代替フロー**:
- FR3 に挙げた形の step があるときは、何も書かずに `write_failed` で止まる。
- step id が重複しているときは、これまでどおり `step not found or ambiguous` になる。

**事後条件**:
- 結果は committed true、stop_reason null になる。
- コミットされた `workflow.yaml` が入力と違うのは、implement の step で編集・追加した行だけである。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | step entry をキーの並び順によらず読む | 直下の `id` キーが `-` の行にあっても後の行にあっても step entry を識別する | - |
| FR2 | `-` の行にある直下のキーを読み、その場で編集する | `-` の行に書かれた `base_commit` や `status` を読み、値をその行で置き換える | - |
| FR3 | 読めない形はこれまでどおり `write_failed` で止める | 対象外の形は何も書かずに止める | - |
| FR4 | `id` が先頭の `workflow.yaml` での振る舞いは変えない | すべての op が変更前と同じバイト列を書く | - |
| FR5 | 報告された形の回帰テスト | `tests/test_workflow_transition_ops.py` にテストを追加する | - |

### 4.2 機能詳細

#### FR1: step entry をキーの並び順によらず読む

**説明**: `workflow-transition.py` は、`workflow` リストの各 entry を、その entry の直下の `id` キーで識別する。`id` キーの位置は、リスト項目（`-`）の行でも、entry の直下キーのインデントにある後の行でもよい。step entry のインデントにあるリスト項目で、最初のキーが `id` でないものは、もう `unreadable workflow step` にならない。step entry のインデントと entry の直下キーのインデント（ダッシュのインデント + 1 + ダッシュの後の空白）は、`- id:` の行からではなく、リスト項目そのものから求める。

**入力**:
- `workflow.yaml`: ファイル - step entry のキーの並び順は問わない

**出力**:
- stdout: 4 キーの結果ドキュメント

**処理フロー**:
```mermaid
flowchart TD
    A[step entry のインデントにあるリスト項目] --> B{直下の id キーがちょうど 1 つで、値が STEP_ITEM_RE の受け付ける形か}
    B -->|Yes| C[その id で step を識別する]
    B -->|No| D[write_failed で止まり、何も書かない]
```

**ビジネスルール**:
- `id` の値として受け付けるのは、現在の STEP_ITEM_RE が受け付ける形（プレーンスカラー。末尾のコメントは任意）だけである。`id` キーが entry のどの行にあっても同じ。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 直下の `id` キー | entry に 1 つだけある | stop_reason `write_failed` |
| `id` の値 | 現在の STEP_ITEM_RE が受け付ける形 | stop_reason `write_failed` |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `write_failed` | FR3 に挙げた形 | 何も書かずに止まる |
| `step not found or ambiguous` | step id の重複 | これまでどおり |

#### FR2: `-` の行にある直下のキーを読み、その場で編集する

**説明**: op が読む・設定するキー（例: `base_commit`、`status`）が step の `-` の行に書かれた直下のキーのとき、`workflow-transition.py` はその行から値を読む。編集では `-` とその後の空白を残したまま、そのキーの値をその場で置き換える。そのキーを無いものとして扱うことはなく、同じキーの行を 2 つ目として追加することもない。

#### FR3: 読めない形はこれまでどおり `write_failed` で止める

**説明**: 次の形は、これまでどおり op を `write_failed` で止め、何も書かない。
- `id` の値がプレーンスカラーでない step（クォート付き、フロー形式など、現在の STEP_ITEM_RE が受け付ける値の形の外にあるもの）
- フローマッピングの step 項目（`- {id: ...}`）
- 直下の `id` キーを持たない step entry
- 直下の `id` キーを 2 つ以上持つ step entry
- `id` キーが直下キーより深くネストした位置にしかない step、または複数行の値の本文の中にしかない step

step id の重複は、これまでどおり `step not found or ambiguous` になる。

#### FR4: `id` が先頭の `workflow.yaml` での振る舞いは変えない

**説明**: step entry がすべて `- id:` から始まる `workflow.yaml` では、どの op も変更前とまったく同じバイト列を書く。

#### FR5: 報告された形の回帰テスト

**説明**: `tests/test_workflow_transition_ops.py` に、create-spec・design・create-plan の step のキーがアルファベット順に並んだ `workflow.yaml`（それぞれ `- artifacts:` と、その後にインデントしたブロックリスト、続いて `completed_at_commit` / `id` / `skipped_reason` / `status` のキー）で `--op start` を実行するテストを置く。このテストは修正前に失敗し（stop_reason `write_failed`）、修正後に通る。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- データ保護（NFR3）: `workflow.yaml` から読んだテキストを出力しない、という既存のルール（stdout には 4 キーの結果ドキュメントだけ、stderr には固定テキストとパス名だけを出す）を、新しい読み取り経路でも守る。新しく読めない step として扱う場合も含む。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- 依存と編集方式（NFR1）: `workflow-transition.py` は Python 標準ライブラリだけを import し、`workflow.yaml` を再シリアライズせず行単位で編集する。編集した値の行以外のバイトは、キーがソートされた step も含めてそのまま残す。
- 変更範囲（NFR2）: 変更は `em-workflow/scripts/workflow-transition.py` とそのテストに限る。create-spec フェーズの文書（`references/phases/create-spec-phase.md` の 11 節、`references/workflow-schema.md`）と `em-workflow/hooks/queue_state_core.py` は変更せず、書き手側のキーの並び順のルールは足さない。

### 5.5 互換性要件
- `id` が先頭の `workflow.yaml` では、どの op も変更前と同じバイト列を書く（FR4）。

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（UI は無い。変更は Python スクリプトとその単体テストに閉じる）。

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし（`workflow.yaml` の書き手側のルールは変えない）。

### 7.2 データ項目
該当なし

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
該当なし

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- `workflow-transition.py` は Python 標準ライブラリだけを import する（NFR1）。
- `workflow.yaml` は再シリアライズせず、行単位で編集する（NFR1）。

### 9.2 ビジネス上の制約
- 修正は読み手側だけにする（NFR2）。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/workflow-step-key-order/**`
- `test-docs/workflow-step-key-order/**`

`feature-docs/workflow-step-key-order/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/workflow-step-key-order/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/workflow-step-key-order/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/workflow-step-key-order/` ディレクトリを生成しないが、宣言された `test-docs/workflow-step-key-order/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| `queue_state_core.py` の `implement_in_progress` は、implement の step 自体が `- id:` から始まらないとき False を返す（既知の制限。要件ではない） | - | 本フィーチャーでは変更しない（前提 A3） |

### 10.2 ビジネスリスク
| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| なし | - | - | - |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1（FR1, FR5）: create-spec・design・create-plan の step が `- artifacts:` から始まり（キーはアルファベット順）、implement の step が `- id: implement` から始まる `workflow.yaml` で、`workflow-transition.py --op start` が committed true、stop_reason null を返す。コミットは implement の step を `status: in_progress` にし、`base_commit` が無いか null のときは `base_commit: <取得した tip>` を設定する。
- [ ] AC-2（FR1, NFR1）: AC-1 の実行で、コミットされた `workflow.yaml` が入力と違うのは implement の step で編集・追加した行だけである。キーがソートされた create-spec・design・create-plan の step はバイト単位で同一である。
- [ ] AC-3（FR1）: create-plan の step が `- artifacts:` から始まる `workflow.yaml` で `--op routeback` を実行すると、その step の既存の `status:` 行が `status: needs_update` に置き換わり、step に 2 つ目の `status` キーは追加されない。
- [ ] AC-4（FR2）: implement の step が `- base_commit: <sha>` から始まり、後の直下キーとして `id: implement` を持つ `workflow.yaml` で、`--op start` は既存の `base_commit` を残し（2 つ目の `base_commit` 行は無い）、`status: in_progress` を設定する。`-` の行に `status:` がある step では、`status` を設定する op がその行の値を置き換え、`-` とその後の空白を残す。
- [ ] AC-5（FR3, NFR3）: FR3 に挙げた各形で、`--op start` が stop_reason `write_failed` で止まり、コミットもワークツリーの変更も無い。既存のテスト `test_a_step_item_of_another_form_stops_with_write_failed`（クォート付き id、フローマッピング）は引き続き通る。
- [ ] AC-6（FR4）: `python3 -m unittest tests.test_workflow_transition tests.test_workflow_transition_ops` と `python3 test/run-tests.py` が通る。既存の id が先頭のフィクスチャ（TestBytePreservation のケースを含む）は変えない。

### 11.2 KPI
| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| 該当なし | - | - |

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1（報告された形で `--op start`）、TS-2（ブロック形式の `tasks:` と queue-state のスタブ）、TS-3（`--op routeback`）、TS-4（`-` の行にある `base_commit` / `status`）
- [ ] 異常系: TS-5（FR3 の各形が `write_failed` で止まり、何も書かれない）
- [ ] 境界値: TS-5 に含む
- [ ] セキュリティ: TS-5 で、新しく読めない step として扱う場合も含めて NFR3 を確かめる
- [ ] パフォーマンス: 該当なし
- [ ] 回帰: TS-6（既存のスイートが変更なしで通る）

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| step entry | `workflow.yaml` の `workflow` リストの各項目 |
| 直下のキー | step entry の直下にあるキー。リスト項目（`-`）の行にあるキーと、entry の直下キーのインデントにある後の行のキー |
| step entry のインデント | `workflow` リストの項目のダッシュのインデント |
| 直下キーのインデント | ダッシュのインデント + 1 + ダッシュの後の空白 |
| 報告された形 | create-spec・design・create-plan の step のキーがアルファベット順に並び、それぞれ `- artifacts:` から始まる `workflow.yaml` |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 修正範囲（`requirement.fix-scope`）: `reader_only`。`workflow-transition.py` だけを直し、step entry をどのキーの並び順でも読めるようにする。create-spec の文書に書き手側のキーの並び順のルールは足さない。
- [x] デザインステップ（`design-step.decision`）: `skip`。UI が無いため、デザインステップは行わない。

### 14.2 未確認・保留事項
- なし

### 14.3 前提

- A1: 書き手側は変えない。`create-spec-phase.md` の 11 節と `workflow-schema.md` にキーの並び順のルールは足さない（`requirement.fix-scope` の回答は `reader_only`）。
- A2: 報告された形では、implement の step は `- id: implement` から始まる。タスクの説明ではキーがソートされたのは create-spec・design・create-plan の step だけとされ、オーケストレーターの確認も一致している。報告元の別プロジェクトのファイルはこの dispatch の入力に無く、確認していない。いずれにしても、`workflow-transition.py` での id が先頭でない implement の step は FR2 が扱う。
- A3: `em-workflow/hooks/queue_state_core.py` は報告された形の影響を受けず、変更しない。`implement_in_progress` は STEP_ID_RE（`^\s*-\s*id:`）の行だけで現在の step を追う。報告された形では implement より前のキーがソートされた step はどの行にも一致しないため、`- id: implement` までは current_step が None のままになる。その後、最初の `status:` 行（implement の step 自身の行）を取るので、結果は正しい。`workflow_has_unread_form` は `tasks` セクション（タスク id、`tasks:` 行のコメント、その中の 0 桁目のコメント、タスクの status の値）だけを読み、`workflow` の step は読まないため、step のキーの並び順で答えは変わらない。既知の制限（要件ではなく注記）: implement の step 自体が `- id:` から始まらないとき、`implement_in_progress` は False を返す。
- A4: `queue-state.py` はこの dispatch の入力に無かった。create-spec が作る空のタスクの形 `tasks: {}` では、`workflow-transition.py` の docstring（ステップ 3）のとおり、start は `queue-state.py` を飛ばす。それ以外の形では `queue_state_core` のタスクセクションの読み取りを通して `workflow.yaml` を読み、これは A3 が扱う。
- A5: `id` の値として受け付けるのは、現在の STEP_ITEM_RE が受け付ける形（プレーンスカラー。末尾のコメントは任意）だけである。`id` キーが entry のどの行にあっても同じ。
- A6: プラグインの version は手で変えない。これは不具合の修正なので、main への push 時に GitHub Actions が patch を上げる（`.claude/rules/core-plugin-version-bump.md`）。

## 15. 参考資料

- `em-workflow/scripts/workflow-transition.py`: 修正対象のスクリプト
- `tests/test_workflow_transition_ops.py`: 回帰テストを置くテストファイル
- `.claude/rules/core-plugin-version-bump.md`: プラグインの version の上げ方
