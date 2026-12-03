---
title: "verify-cap-terminal-step"
created_date: 2026-12-03
status: draft
---

# verify-cap-terminal-step - 要件定義書

## 1. 概要

### 1.1 背景
verify の rework 上限に達して止まった batch 走行（停止点 `verify-rework-cap`）について、batch 構造化結果の `step` の値が、`em-workflow/references/batch-terminal-line.md` と `em-workflow/skills/develop/SKILL.md` で食い違っている。SKILL.md は「cap 到達走行の実行した step は verify である」と書いている。一方、契約の `no-step` の規則（「そのターンで step を実行していない、または停止が Step B の外で起きる」）は、retrospect と Step C を経て Step C の後に結果を出すこの走行にも当てはまる。

### 1.2 目的
- `verify-rework-cap` で止まった batch 走行の `step` の値を、batch-terminal-line.md と SKILL.md で同じ `verify` にする。
- `no-step` の規則と `verify-rework-cap` の例外の優先順位を契約で 1 つに決め、cap 到達走行について読み手が読み取る `step` の値を 1 つにする。

### 1.3 スコープ
- `em-workflow/references/batch-terminal-line.md` の `## Field values` の `step` の項目と、Step C を実行するターンについての記述
- 上記に対応するテストの追加

対象外:
- `em-workflow/skills/develop/SKILL.md` の文言（変更しない）
- 停止理由コードの集合、Stop point coverage の表、`step` の値の定義域、`state` `completed` → `retrospect` の規則
- プラグインの version

## 2. ビジネス要件

### 2.1 ビジネス目標
- verify の rework 上限に達して batch 走行が止まったとき（停止点 `verify-rework-cap`）、batch 構造化結果の `step` の値が `em-workflow/references/batch-terminal-line.md` と `em-workflow/skills/develop/SKILL.md` で同じで、その値は `verify` である。
- 契約が `no-step` の番兵の規則と `verify-rework-cap` の例外の優先順位を 1 つに定め、cap 到達走行について読み手が読み取る `step` の値が 1 つになる。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| batch 構造化結果の読み手 | batch 走行の結果から `step` の値を読む |

### 2.3 期待される効果
- cap 到達走行の `step` の値が契約と SKILL.md で一致する
- cap 到達走行について、契約から読み取れる `step` の値が 1 つになる

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | cap 到達走行の `step` の値を読む | batch 構造化結果の読み手 | 高 |

### 3.2 ユースケース詳細

#### UC01: cap 到達走行の `step` の値を読む

**アクター**: batch 構造化結果の読み手

**事前条件**:
- batch 走行が停止点 `verify-rework-cap` で止まり、retrospect と Step C を経て、Step C の後に結果を出している

**基本フロー**:
1. batch-terminal-line.md の `## Field values` の `step` の項目を読む
2. `verify-rework-cap` の例外が `no-step` の規則より優先されることから、`step` の値 `verify` を得る

**事後条件**:
- 読み取った値が、SKILL.md の「cap 到達走行の実行した step は verify である」と一致する

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 契約に verify-rework-cap の step の例外を書く | `verify-rework-cap` の停止は `step` `verify` を取る | 高 |
| FR2 | 例外は no-step の規則より優先される | 例外の優先順位を `step` の項目に書く | 高 |
| FR3 | Step C の非対称の記述に cap 到達走行を含める | Step C を実行するターンの記述に `verify` を加える | 高 |
| FR4 | no-step の停止点の集合を変えない | `no-step` の停止点は 4 つのまま | 高 |
| FR5 | SKILL.md の記述を保ち、契約と一致させる | SKILL.md の文言は変えない | 高 |
| FR6 | verify-rework-cap の step の値の回帰テスト | 契約と SKILL.md の値の一致を確かめる | 高 |

### 4.2 機能詳細

#### FR1: 契約に verify-rework-cap の step の例外を書く

**説明**: `em-workflow/references/batch-terminal-line.md` の `## Field values` の `step` の項目に、停止点 `verify-rework-cap` に結び付いた停止は `step` `verify` を取ると書く。

**ビジネスルール**:
- この走行は retrospect と Step C を経て、Step B の外である Step C の後に結果を出すが、それでも `step` は `verify` を取る。

#### FR2: 例外は no-step の規則より優先される

**説明**: 同じ項目に、`verify-rework-cap` の例外が `no-step` の番兵の規則（「そのターンで step を実行していない、または停止が Step B の外で起きる」の条件）より優先されると書く。

**ビジネスルール**:
- それ以外のすべての停止では、`no-step` の条件がこれまでどおり適用される。

#### FR3: Step C の非対称の記述に cap 到達走行を含める

**説明**: Step C を実行するターンについての記述（現在: 通常の完了は `retrospect`、`step-c-abort` は `no-step`）に、cap 到達走行も挙げる。cap 到達走行は `verify` で、その値をどの規則が決めるかも書く。

#### FR4: no-step の停止点の集合を変えない

**説明**: `verify-rework-cap` は `no-step` の停止点ではない。契約が挙げる `no-step` の停止点は、`stop-condition-6`、`step-a-abort`、`step-c-abort`、`stop-condition-4` の 4 つのままとする。

**ビジネスルール**:
- `tests/test_batch_stop_contract.py` の既存の取り出し（`_extract_no_step_stop_points` を `NO_STEP_STOP_POINTS` と比べる）は、引き続きこの 4 つだけを返す。
- 新しい文言がその取り出しの読む範囲に入る場合は、文言を別の場所に置くか取り出しを変えるかのどちらかで、結果を 4 つに保つ。どちらの場合も、期待する集合は増やさない。

#### FR5: SKILL.md の記述を保ち、契約と一致させる

**説明**: `em-workflow/skills/develop/SKILL.md` の「バッチ構造化結果」にある cap 到達走行の記述「cap 到達走行の実行した step は verify である」を保ち、契約と一致させる。

**ビジネスルール**:
- SKILL.md には、これまでどおり理由コードの文字列を再掲しない。

#### FR6: verify-rework-cap の step の値の回帰テスト

**説明**: `tests/` の下の unittest が、batch-terminal-line.md が `verify-rework-cap` に割り当てる `step` の値と、SKILL.md が cap 到達走行について書く値を読む。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 値の食い違い | 2 つの値が異なる | テストが失敗する |
| 例外の記述がない | 契約が例外を書いていない | テストが失敗する |
| 優先順位の記述がない | 契約が例外の `no-step` の規則に対する優先を書いていない | テストが失敗する |

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし

### 5.2 セキュリティ要件
- データ保護: NFR5 フィーチャーの文書に、Notion の URL とホームディレクトリの下の絶対パスを含めない。

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- NFR1: 既存のテストが確かめている次の文言をそのまま残す。
    - 'names the step EXECUTED in that turn'
    - 'take precedence over the general rule'
    - 'the seven `workflow.yaml` step ids (...)' とその後に続く 'single sentinel `no-step`'
    - 'When `state` is `completed` the value is always `retrospect`'
    - 1 つの物理行にある '`no-step` applies whenever'
    - 'no `workflow.yaml` step was executed in that turn, or the stop occurs outside Step B'
    - 'examples, not an exhaustive list'
    - '`stop-condition-4` stop takes `no-step` when no step was executed in that turn'
    - 'otherwise the general rule applies'
    - 'raised in Step A.5'
    - 'command-approval refusal-pattern hard fail'
    - 'Step C is not a `workflow.yaml` step'
    - 'normal completion is `retrospect`'
    - '`step-c-abort` is `no-step`'
- NFR2: 新しいテストの照合ごとに、変更前の実際の文言（それ以外は正しい形）から作った否定の確認と、空振りでないことの確認を置く。`tests/test_batch_stop_contract.py` の既存の慣習に従う。
- NFR3: テストは Python 標準ライブラリの `unittest` だけを使い、`tests/test_*.py` に置き、test/README.md の命名の決まりに従う。
- NFR4: プラグインの version は変更しない。patch を上げるのは Actions が行う。

### 5.5 互換性要件
該当なし

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| batch 構造化結果 | `step` | 文字列 | ○ | `verify-rework-cap` で止まった走行では `verify` |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
該当なし

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- `no-step` の停止点の集合は 4 つのまま変えない（FR4）。
- 既存のテストが確かめている文言を残す（NFR1）。
- SKILL.md の文言は変えない（FR5）。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/verify-cap-terminal-step/**`
- `test-docs/verify-cap-terminal-step/**`

`feature-docs/verify-cap-terminal-step/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/verify-cap-terminal-step/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/verify-cap-terminal-step/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/verify-cap-terminal-step/` ディレクトリを生成しないが、宣言された `test-docs/verify-cap-terminal-step/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 新しい文言が `_extract_no_step_stop_points` の読む範囲に入る | - | FR4 |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: batch-terminal-line.md の `## Field values` の `step` の項目を読むと、`verify-rework-cap` の停止の `step` の値として `verify` が得られる。（FR1）
- [ ] AC-2: `step` の項目が、`verify-rework-cap` の例外が `no-step` の番兵の規則より優先されると書いている。（FR2）
- [ ] AC-3: Step C の非対称の記述が 3 つの結果を挙げている。通常の完了は `retrospect`、`step-c-abort` は `no-step`、cap 到達走行は `verify`。（FR3）
- [ ] AC-4: 契約と SKILL.md が、cap 到達走行について同じ `step` の値 `verify` を与え、再現手順で食い違いが出なくなっている。（FR1、FR5）
- [ ] AC-5: 新しいテストが 2 つの文書にわたって `verify-rework-cap` の `step` の値を確かめ、否定の確認を持つ。`python3 -m unittest discover -s tests` が通り、4 つの `no-step` の集合を含む既存の確認の期待は変わらない。（FR4、FR6、NFR1、NFR2）

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 契約から `verify-rework-cap` の `step` の値 `verify` を取り出す（TS-1）、優先順位の記述（TS-2）、SKILL.md との一致（TS-3）
- [ ] 異常系: 変更前の実際の `step` の項目が TS-1 と TS-2 の照合で拒否される（TS-4）
- [ ] 境界値: 該当なし
- [ ] セキュリティ: 該当なし
- [ ] パフォーマンス: 該当なし
- [ ] 回帰: `_extract_no_step_stop_points` が 4 つの `NO_STEP_STOP_POINTS` と一致し、スイート全体が通る（TS-5）

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| cap 到達走行 | verify の rework 上限に達して、停止点 `verify-rework-cap` で止まった batch 走行 |
| `no-step` | `step` の番兵の値。そのターンで `workflow.yaml` の step を実行していない、または停止が Step B の外で起きるときに使う |

## 14. 確認事項

### 14.1 確認済み事項

なし

### 14.2 未確認・保留事項
前提として置いた事項:
- [ ] A1（取り消し可）: 修正は、`step` の値の規則を持つ batch-terminal-line.md で行う。SKILL.md の既存の記述はすでに正しく、文言はそのまま残す。
- [ ] A2（取り消し可）: 例外は `verify-rework-cap` に結び付いた停止だけに適用する。`step-c-abort` は、cap 到達走行の中で起きたものも含めて `no-step` のままで、その結び付きはこのフィーチャーでは変えない。
- [ ] A3（取り消し可）: 例外は、停止理由コードの集合、Stop point coverage の表、`step` の値の定義域、`state` `completed` → `retrospect` の規則を変えない。
- [ ] A4（取り消し可）: `tests/test_batch_stop_contract.py` が確かめる 4 つの `no-step` の停止点の集合は、保つべき不変条件とする。

## 15. 参考資料

- `em-workflow/references/batch-terminal-line.md`: `## Field values` の `step` の項目
- `em-workflow/skills/develop/SKILL.md`: 「バッチ構造化結果」の cap 到達走行の記述
- `tests/test_batch_stop_contract.py`
