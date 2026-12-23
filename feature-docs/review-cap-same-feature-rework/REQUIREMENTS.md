---
title: "review-cap-same-feature-rework"
created_date: 2026-12-17
status: draft
---

# review-cap-same-feature-rework - 要件定義書

## 1. 概要

### 1.1 背景
batch 実行で review が rework の上限に達し、critical / high の指摘が残ったとき、
今はその指摘が別タスクとして切り出される。別タスクは main から始まるため、
そこでは直せない。

あわせて、次の 2 つの不具合がある。

- 指摘を deferred にしているのに、residual_critical_high が 0 と記録される。
- 1 回の実行の中で、同じ指摘が 2 回起票される。

### 1.2 目的
- 残った critical / high の指摘を、同じ feature の rework として扱い、
  マージ前に同じ integration ブランチで直す。
- 指摘を残したまま main にマージする経路を作らない。
- residual_critical_high の記録と、同じ指摘の二重起票を直す。

### 1.3 スコープ
- 対象: em-workflow の batch モードの review フェーズ（rework 上限に達したときの扱い、
  次回起動での同じ feature の rework、同じ指摘の rework 上限、triage 起票）、
  residual_critical_high の数え方、これらを固定するテスト。
- 対象外: loop-develop（dispatcher）の変更（NFR3）、scripts/merge-preflight.py の
  判定の変更（NFR1）、対話モードの review の振る舞い（FR6 の数え方を除く。NFR6）。

## 2. ビジネス要件

### 2.1 ビジネス目標
- batch 実行が rework 上限に達して critical / high が残ったとき、その指摘を
  main から始まる別タスクにせず、同じ feature の rework としてマージ前に
  同じ integration ブランチで直す。
- 指摘を残したまま main にマージする経路を作らない。dispatcher の
  unresolved_findings の判定はそのまま残す。
- 関連する 2 つの不具合を直す。指摘を deferred にしているのに
  residual_critical_high が 0 と記録される不具合と、1 回の実行の中で同じ指摘が
  2 回起票される不具合。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| batch 実行の利用者 | dispatcher から em-workflow を batch モードで起動し、feature を進める利用者 |

### 2.3 期待される効果
- 残った critical / high の指摘が、同じ integration ブランチでマージ前に直る。
- residual_critical_high が、残っている critical / high の件数と一致する。
- 同じ指摘が 1 回の実行の中で 2 回起票されない。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | rework 上限で止まり、次回起動で同じ feature の rework を続ける | dispatcher（batch 実行） | 高 |
| UC02 | 同じ指摘の rework 上限に達して、人の判断待ちで止まる | dispatcher（batch 実行） | 高 |

### 3.2 ユースケース詳細

#### UC01: rework 上限で止まり、次回起動で同じ feature の rework を続ける

**アクター**: dispatcher（batch 実行）

**事前条件**:
- batch モードの review が、今回の起動での rework 上限に達している。
- critical / high の指摘が残っている。

**基本フロー**:
1. orchestrator は残った指摘を deferred にせず、review ステップを completed にしない（FR1）。
2. orchestrator は次回起動で同じ feature の rework を始められる状態（workflow.yaml とラウンド記録）をコミットし、ターンを終える（FR1）。
3. orchestrator は、受け手の契約が同じ feature をその feature 名で再起動する形の batch 構造化結果を出す（FR2）。
4. 次回、feature 名で起動されると、orchestrator は止まったラウンドの残った critical / high の指摘を渡して rework-planner を呼ぶ（FR3）。
5. 合成された rework タスクが同じ feature に加わり、同じ integration ブランチで implement・review・verify を通る（FR3）。

**代替フロー**:
- 同じ指摘（stable_id）の rework が上限に達しているとき、または feature 全体の rework が総上限に達しているときは UC02 に進む（FR4）。

**事後条件**:
- 残った critical / high の指摘は、main から始まる別タスクとして起票されていない（FR5）。

#### UC02: 同じ指摘の rework 上限に達して、人の判断待ちで止まる

**アクター**: dispatcher（batch 実行）

**事前条件**:
- 残った指摘の stable_id が、同じ指摘ごとの rework 上限に達している。または、feature 全体の review 起因の自動 rework が総上限に達している。

**基本フロー**:
1. 実行は、人の判断が要る状態で止まる（FR4）。

**代替フロー**:
- なし

**事後条件**:
- 別タスクは起票されていない。マージにも進んでいない（FR4）。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 状態 |
|----|--------|------|------|
| FR1 | rework 上限で review を完了にしない | batch モードで上限に達して critical / high が残ったら、deferred にせず review を completed にせず、次回起動で同じ feature の rework を始められる状態をコミットしてターンを終える | assumed |
| FR2 | 同じ feature を再開できる停止結果 | FR1 の停止で出す batch 構造化結果は、受け手の契約が同じ feature を feature 名で再起動するもの | assumed |
| FR3 | 次回起動での同じ feature の rework | 次回起動で残った指摘から rework-planner を呼び、同じ integration ブランチで implement・review・verify を通る | assumed |
| FR4 | 同じ指摘の rework 上限 | 同じ stable_id の rework に上限を設け、達したら人の判断待ちで止まる。feature 全体の総上限も設ける | assumed |
| FR5 | 残った critical / high を別タスクにしない | 同じ feature の rework に回る指摘は、どの起票経路でも main から始まる別タスクとして起票しない | assumed |
| FR6 | residual_critical_high の数え方を正す | deferred を含め、残っている critical / high の件数にする | ok |
| FR7 | 1 回の実行の中で二重起票しない | 同じ stable_id を 1 回の実行の中で 2 回起票しない | ok |
| FR8 | 今の記述を先にテストで固定する | 実装前に今の記述をテストに書き、新しい振る舞いのテストが先に失敗することを確かめる | ok |

### 4.2 機能詳細

#### FR1: rework 上限で review を完了にしない

**説明**: batch モードで、review が今回の起動での rework 上限に達し、critical / high の
指摘が残っているとき、orchestrator はその指摘を deferred にせず、review ステップを
completed にしない。次回起動で同じ feature の rework を始められる状態
（workflow.yaml とラウンド記録）をコミットし、ターンを終える。

**ビジネスルール**:
- 停止時、workflow[review].status は in_progress のまま、review.needs_rework は true にし、rework 待ちの記録（対象のラウンド番号）を残す（A4）。

#### FR2: 同じ feature を再開できる停止結果

**説明**: FR1 の停止で出す batch 構造化結果は、受け手の契約が同じ feature を
その feature 名で再起動するものにする。

**ビジネスルール**:
- 停止結果は state phase_done / reason none / step review とする（A1）。
- 停止理由コードは追加しない。13 個のコードはそのまま残す（A1）。

#### FR3: 次回起動での同じ feature の rework

**説明**: feature 名で次に起動されたとき、orchestrator は止まったラウンドの残った
critical / high の指摘を渡して rework-planner を呼ぶ。合成された rework タスクは
同じ feature に加わり、同じ integration ブランチで implement・review・verify を通る。
順序と不変条件は references/rework-task-synthesis.md の Section 10/11 にある
review 起因の rework に、変えずに従う。前回の起動で使い切った起動ごとの rework
カウンタは、この rework を妨げない。

**ビジネスルール**:
- 次回起動の review フェーズは、新しいラウンドを始める前に rework 待ちの記録を読み、対象ラウンドの未解決の critical / high から rework-planner を呼ぶ。記録は、検証済みの rework パッチを適用したときに消費する。そのコミットは --once の区切りになる（A4）。

#### FR4: 同じ指摘の rework 上限

**説明**: 同じ指摘（stable_id）に対する同じ feature の rework には上限を設ける。
上限に達したら、人の判断が要る状態で止まる。別タスクも起票せず、マージにも進まない。
さらに、1 つの feature の review 起因の自動 rework には総上限を設ける（A7）。

**ビジネスルール**:
- 起動ごとの自動 rework 1 回の制限は残す（起動の中だけ）。batch.review_rework_count は、適用した回数の累計として残す（A2）。
- batch.review_rework.finding_counts（stable_id → 適用回数）を加える。同じ指摘の上限は 2。検証済みの rework パッチを適用したときだけ、対象の id ごとに 1 回ずつ増やす。未設定は空として読む（A2）。
- 1 つの feature の review 起因の自動 rework は、適用した回数の累計で 3 回までとする。3 回以上で critical / high が残っていれば、同じ指摘の上限と同じ介入停止にする。2 つの上限は、起動ごとの中断の判定より先に評価する（A7）。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 同じ指摘の上限到達 | 残った stable_id が同じ指摘ごとの上限に達している | review を failed として書き（workflow のステップと review ブロック）、指摘は unresolved のまま残し、上限の理由と stable_id を記録して stop-condition-3 / step_needs_intervention で止まる（A3） |
| 総上限到達 | feature 全体の review 起因の自動 rework が 3 回以上で critical / high が残っている | 同じ指摘の上限と同じ介入停止（A7） |

#### FR5: 残った critical / high を別タスクにしない

**説明**: 同じ feature の rework に回る残った critical / high の指摘は、Phase R4 の
triage 起票を含め、em-workflow のどの起票経路でも、main から始まる別の Notion
タスクとして起票しない。

**ビジネスルール**:
- Phase R4 の triage 起票は、rework の対象になる critical / high の指摘を除く（A3、A5）。
- その集合に入らない脆弱性の指摘は、今の起票を続ける（A5）。

#### FR6: residual_critical_high の数え方を正す

**説明**: ラウンド記録（reviews/roundN.yaml）と workflow.yaml の review ブロックの
residual_critical_high は、deferred を含め、残っている critical / high の指摘の件数と
等しくする。今ある除外はそのまま残す。fixed、declined、resolution_reason が
'unverified' で始まる unresolved の 3 つ。この数え方の変更の後も、対話モードの
明示的な受け入れの経路が完了できるように、完了ゲートの文言を書き直す。

#### FR7: 1 回の実行の中で二重起票しない

**説明**: 1 回の実行の中で、同じ指摘（stable_id）を 2 回起票しない。

#### FR8: 今の記述を先にテストで固定する

**説明**: 実装の前に、今の記述にあるケース（上限での defer の振る舞い、
residual_critical_high の数え方、triage 起票の扱い）を tests/ にテストとして書き、
新しい振る舞いのテストが先に失敗することを確かめる。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 該当なし

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- NFR1: scripts/merge-preflight.py の判定（unresolved_findings: RESOLVED は fixed と declined。deferred は未解決）は変えない。
- NFR2: critical / high が残ったまま main にマージする経路、またはマージできる状態を開く経路を足さない。
- NFR3: この feature では loop-develop（dispatcher）を変えない。変更が要るときは別タスクとして切り出す。
- NFR4: テストは Python 標準ライブラリの unittest だけを使い、tests/test_*.py に置く（test/README.md）。
- NFR5: プラグインの version は触らない（.claude/rules/core-plugin-version-bump.md: GitHub Actions が patch を上げる）。

### 5.5 互換性要件
- NFR6: 対話モードの review の振る舞い（もう 1 ラウンド / rework / 明示的な受け入れ）は変えない。ただし、両モードが共有する FR6 の数え方は除く。

## 6. UI/UX要件

該当なし（UI や画面出力を持たない）。

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| workflow.yaml の batch ブロック | review_rework_count | 整数 | × | 適用した rework 回数の累計（A2） |
| workflow.yaml の batch ブロック | review_rework.finding_counts | stable_id → 適用回数の対応 | × | 同じ指摘ごとの適用回数。未設定は空として読む（A2） |
| ラウンド記録 / review ブロック | residual_critical_high | 整数 | ○ | deferred を含め、残っている critical / high の件数（FR6） |
| rework 待ちの記録 | 対象ラウンド番号 | 整数 | ○ | FR1 の停止で残し、検証済みの rework パッチの適用で消費する（A4） |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| dispatcher（loop-develop） | batch 構造化結果（references/batch-terminal-line.md の形式） | state / reason / step / feature |

### 8.2 API仕様要件
- FR1 の停止結果は state phase_done / reason none / step review とする（A1）。

## 9. 制約条件

### 9.1 技術的制約
- テストは Python 標準ライブラリの unittest だけを使う（NFR4）。
- scripts/merge-preflight.py の判定は変えない（NFR1）。

### 9.2 ビジネス上の制約
- loop-develop（dispatcher）を変えない（NFR3）。
- プラグインの version は触らない（NFR5）。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/review-cap-same-feature-rework/**`
- `test-docs/review-cap-same-feature-rework/**`

`feature-docs/review-cap-same-feature-rework/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-cap-same-feature-rework/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/review-cap-same-feature-rework/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/review-cap-same-feature-rework/` ディレクトリを生成しないが、宣言された `test-docs/review-cap-same-feature-rework/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 完了時に起票された 3 件は、em-workflow の記述された経路（Step C）に無い | 中 | 外部サービスが実行レポートから切り出した後続タスクと推定する（A6）。em-workflow 側は critical / high を残したまま Step C に着かないことで重複を解く（FR1 / FR4）。dispatcher 側の変更が要るときは別タスクにする（NFR3） |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1）: batch モードが rework 上限に達して critical / high が残ったとき、review は完了しない。実行は同じ feature の rework として続けられる形で止まる。
- [ ] AC2（FR2, FR3）: 停止の次の起動（feature 名での再開）で、残った指摘から作った rework タスクが同じ feature に加わり、同じ integration ブランチで実装・review・verify を進む。
- [ ] AC3（FR4）: 同じ指摘を際限なく rework し続けないための上限がある。
- [ ] AC4（FR5）: 残った critical / high の指摘は、main から始まる別の Notion タスクとして起票されない。
- [ ] AC5（FR6）: ラウンド記録の residual_critical_high は、deferred を含め、残っている critical / high の件数と等しい。
- [ ] AC6（FR7）: 1 回の実行の中で、同じ指摘は 2 回起票されない。
- [ ] AC7（FR8）: 今の記述にあるケースを先にテストに書き、実装前にその失敗を確かめる。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 上限で止まった後、次回起動で同じ feature の rework が implement・review・verify を通る（TS-3）
- [ ] 異常系: 同じ stable_id が上限に達したとき、起票もマージもせず介入停止になる（TS-4）
- [ ] 境界値: 同じ指摘の上限の手前と上限ちょうど（TS-4）
- [ ] 回帰: tests/test_batch_stop_contract.py と tests/test_next_action.py が通り続け、FR1 の停止結果が batch-terminal-line.md の形式に合う（TS-7）

詳細は SPEC.md の Test Scenarios（TS-1 〜 TS-7）を参照する。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| residual_critical_high | ラウンド記録と workflow.yaml の review ブロックに記録する、残っている critical / high の指摘の件数 |
| stable_id | 指摘を識別する ID。同じ指摘の rework 回数と起票の重複排除に使う |
| 同じ feature の rework | 残った指摘から rework タスクを合成し、同じ feature・同じ integration ブランチで直すこと |

## 14. 確認事項

### 14.1 確認済み事項

- [x] FR6 / FR7 / FR8: 状態 ok で確定している。
- [x] A1: FR1 の停止は state phase_done / reason none / step review を出す。batch-terminal-line.md の 'Field values'（state の項目）の受け手の契約は、phase_done を見た受け手が同じ feature をその feature の値で再起動すると既に書いているので、loop-develop の変更は要らない。新しい停止理由コードは足さず、13 個のコードはそのまま残す。phase_done の発行条件に「review の rework 待ち」による中断を加える。
- [x] A2: 起動ごとの自動 rework 1 回の制限は残す（起動の中だけ）。batch.review_rework_count は、適用した回数の累計として残す。batch.review_rework.finding_counts（stable_id → 適用回数）を加え、同じ指摘の上限は 2 とする。検証済みの rework パッチを適用したときだけ、対象の id ごとに 1 回ずつ増やす。未設定の対応は空として読む。
- [x] A3: 残った stable_id が同じ指摘ごとの上限（または総上限）に達しているときは、review を failed として書き（workflow のステップと review ブロック）、指摘は unresolved のまま残し、上限の理由と stable_id を記録して、stop-condition-3 / step_needs_intervention で止まる。Phase R4 の triage 起票は rework の対象の指摘を除く。
- [x] A4: 上限での停止時、workflow[review].status は in_progress のまま、review.needs_rework は true にし、rework 待ちの記録（対象のラウンド番号）を残す。次回起動の review フェーズは、新しいラウンドを始める前にそれを読み、対象ラウンドの未解決の critical / high から rework-planner を呼ぶ。記録は、検証済みの rework パッチを適用したときに消費する（そのコミットは --once の区切り）。
- [x] A5: triage 起票（review-phase.md の Phase R4）は、同じ feature の rework に回る critical / high の指摘を除く。その集合に入らない脆弱性の指摘は、今の起票を続ける。
- [x] A6: 完了時の 3 件の起票は、em-workflow の記述された経路（Step C）に無い。batch-mode.md に書かれた「外部サービスがそのレポートを読んで後続タスクを切り出す」によって、外部サービスが実行レポートから切り出した後続タスクと推定する。em-workflow は critical / high を残したまま Step C に着かないことで重複を解く（FR1 / FR4）。それ以上の dispatcher 側の変更は別タスクにする。
- [x] A7: 総上限を加える。1 つの feature の review 起因の自動 rework は、適用した回数の累計で 3 回までとする。3 回以上で critical / high が残っていれば、同じ指摘の上限と同じ介入停止にする。2 つの上限は、起動ごとの中断の判定より先に評価する。
- [x] A8: A2 に統合した（カウンタの形）。

### 14.2 未確認・保留事項
- [ ] FR1 〜 FR5 は状態 assumed（上の前提 A1 〜 A7 に基づく。いずれも取り消し可能）。

## 15. 参考資料

- em-workflow/references/batch-terminal-line.md: 停止結果の形式と受け手の契約
- em-workflow/references/rework-task-synthesis.md: review 起因の rework の順序と不変条件（Section 10/11）
- em-workflow/references/review-phase.md: Phase R4 の triage 起票、Phase R5
- em-workflow/references/batch-mode.md: review.residual-critical-high の行
- em-workflow/scripts/next-action.py: LINEAGE_CAP、evaluate()
- em-workflow/scripts/merge-preflight.py: unresolved_findings の判定
- em-workflow/skills/develop/SKILL.md: verify フェーズ、Step C
