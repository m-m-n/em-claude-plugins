---
title: "decide-tier-nonfinite-rule-guard"
created_date: 2026-12-04
status: draft
---

# decide-tier-nonfinite-rule-guard - 要件定義書

## 1. 概要

### 1.1 背景
- ルール表の許容誤差（`probability_sum_tolerance`）や下限が壊れているとき、decide-tier.py が minimal に倒れる（フェイルオープンする）。
- 確率合計と 1 の差が許容誤差ちょうどの正しい入力が、浮動小数の丸め誤差で拒否される。
- 4 バケット揃っていない判定スコアを `tier_decision.confidence` へ転記する規則が 1 つに決まっておらず、関係する 3 文書で食い違いうる。

### 1.2 目的
- ルール表の許容誤差や下限が壊れているとき、decide-tier.py が minimal に倒れず（フェイルオープンせず）、full に倒れるようにする。
- 確率合計が許容誤差ちょうどの正しい入力を、丸め誤差で拒否しないようにする。
- 4 バケット揃っていない判定スコアを `tier_decision.confidence` へ転記する規則を 1 つに決め、関係する 3 文書で食い違わないようにする。

### 1.3 スコープ
- decide-tier.py の評価器（許容誤差・下限の不備検出、確率合計の境界の判定、docstring）
- tier-rules.yaml のコメント（`probability_sum_tolerance` / `threshold_rows`）
- create-spec-phase.md の Tier-decision record mapping 表、phase-state.md の tier decision persistence 節、skills/develop/SKILL.md の Step A 手順 8
- 上記を確かめる tests/ 配下のテスト

スコープ外:
- 有限で負の下限、[0,1] の外にある有限の下限、1 以上などの大きすぎる有限の許容誤差の不備検出
- しきい値行の比較（`value < floor`。`bucket0_1_sum_floor` の 2 バケット和を含む）の変更
- ルール表全体を事前に検証する処理

## 2. ビジネス要件

### 2.1 ビジネス目標
- ルール表の許容誤差や下限が壊れているとき、decide-tier.py が minimal に倒れず、full に倒れる。
- 確率合計が許容誤差ちょうどの正しい入力を、丸め誤差で拒否しない。
- 4 バケット揃っていない判定スコアの `tier_decision.confidence` への転記規則が 1 つに決まり、3 文書で食い違わない。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- 壊れたルール表で tier が minimal に決まらない。
- 許容誤差ちょうどの確率合計が検証を通る。
- `tier_decision.confidence` の転記規則が create-spec-phase.md の対応表 1 か所で決まる。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | 許容誤差の不備検出 | 非有限または負の `probability_sum_tolerance` をルール表の不備として扱う |
| FR2 | 下限の不備検出 | 非有限の下限（`bucket0_floor` / `bucket0_1_sum_floor`）をルール表の不備として扱う |
| FR3 | 合計の境界値を受理 | 合計と 1 の差が許容誤差ちょうどの入力を検証で通す |
| FR4 | 欠損バケットの confidence 転記規則 | `score.probabilities` にあるバケットだけを `tier_decision.confidence` に転記する |
| FR5 | 説明文の更新 | decide-tier.py の docstring と tier-rules.yaml のコメントに FR1・FR2 の扱いを反映する |

### 4.2 機能詳細

#### FR1: 許容誤差の不備検出

**説明**: `probability_sum_tolerance` が数値でも、非有限（NaN / +Infinity / -Infinity）または負のときはルール表の不備として扱う。欠落・非数値のときの既存の扱いは変えない。

**入力**:
- `probability_sum_tolerance`: 数値 - ルール表の確率合計の許容誤差

**出力**:
- `tier`: `full`
- `decided_by`: `fallback_matrix:malformed_input`
- `reason`: `probability_sum_tolerance` を含む

**ビジネスルール**:
- `probability_sum_tolerance` が 0 のときは正しい値として扱う。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 許容誤差が非有限 | NaN / +Infinity / -Infinity | full / `fallback_matrix:malformed_input`、reason に `probability_sum_tolerance` |
| 許容誤差が負 | 0 未満の有限値 | full / `fallback_matrix:malformed_input`、reason に `probability_sum_tolerance` |

#### FR2: 下限の不備検出

**説明**: しきい値行が宣言する下限（`bucket0_floor` / `bucket0_1_sum_floor`）が非有限のときはルール表の不備として扱う。検出は、欠落・非数値の下限と同じく、上から評価してその行に到達したときに行う。

**入力**:
- `bucket0_floor` / `bucket0_1_sum_floor`: 数値 - しきい値行の下限

**出力**:
- `tier`: `full`
- `decided_by`: `fallback_matrix:malformed_input`
- `reason`: 該当する項目名を含む

**ビジネスルール**:
- 到達しなかった下の行の不備は検出しない。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 下限が非有限 | 到達した行の `bucket0_floor` / `bucket0_1_sum_floor` が NaN / +Infinity / -Infinity | full / `fallback_matrix:malformed_input`、reason に該当する項目名 |

#### FR3: 合計の境界値を受理

**説明**: 4 バケットの合計と 1 の差が `probability_sum_tolerance` ちょうどの入力は、検証を通す。浮動小数の丸め誤差で境界ちょうどの入力を拒否しない。

**入力**:
- 4 バケット（"0"-"3"）の確率

**ビジネスルール**:
- 既定表で合計 0.98 と 1.02 の入力は検証を通る。
- 許容誤差を超える入力（既定表で合計 0.97 と 1.03）は、これまでどおり full / `fallback_matrix:malformed_input` とし、reason に合計を含める。

**バリデーション**:
| 項目 | ルール | 不合格時 |
|------|--------|----------|
| 4 バケットの合計 | 合計と 1 の差が `probability_sum_tolerance` 以下 | full / `fallback_matrix:malformed_input`、reason に合計 |

#### FR4: 欠損バケットの confidence 転記規則

**説明**: `tier_decision.confidence` の各エントリには、対応する `bases` エントリの `score.probabilities` にあるバケット "0"-"3" だけを転記する。

**ビジネスルール**:
- 値は数値でないものも含めてそのまま写す。
- 無いバケットは埋めずに無いままにする。
- `probabilities` が無いか、マッピングでないときは、その basis の confidence の値を空のマッピングにする。
- `bases` エントリ 1 件につき confidence エントリ 1 件という対応は保つ。
- schema_version 1 の記録（`score` ではなく `probabilities` と綴る）にも同じ規則を当てる。
- この規則は create-spec-phase.md の Tier-decision record mapping 表が持ち、phase-state.md の tier decision persistence 節と skills/develop/SKILL.md の Step A 手順 8 は、その表を引用する。

#### FR5: 説明文の更新

**説明**: decide-tier.py の docstring（ルール表の不備の説明）と、tier-rules.yaml の `probability_sum_tolerance` / `threshold_rows` のコメントに、FR1 と FR2 の不備の扱いを反映する。

## 5. 非機能要件

| ID | 内容 |
|----|------|
| NFR1 | 評価器には、しきい値の数値リテラルも数値の既定値も持たせない。`row.get(<member>, <数値>)` の形を使わず、同じ行で confidence の直後に比較演算子を書かない（既存テストの検査対象）。 |
| NFR2 | CLI はどの入力でも終了コード 0 で終わり、厳格な JSON を 1 行出力する。非有限値に触れる理由文でも、NaN / Infinity のトークンを出力しない。 |
| NFR3 | テストは tests/ 配下で標準ライブラリだけを使い、`python3 -m unittest discover -s tests` で見つかるようにする。本物の tier-rules.yaml は変えず、メモリ上の辞書か一時ファイルのルール表を使う。文字列照合を使うテストには、否定の証明と non-vacuity guard を付ける。 |
| NFR4 | プラグインの version は変えない。 |
| NFR5 | 既存の tier 関連テスト（test_decide_tier_final_score / test_tier_evaluator_contract / test_tier_rules / test_tier_record_schema_v2）は、変更せずに通る。 |

## 6. UI/UX要件

該当なし（UI を持たない CLI スクリプトと、Markdown / YAML 文書だけの変更）

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| ルール表 | `probability_sum_tolerance` | 数値 | ○ | 非有限または負は不備（FR1）。0 は正しい値 |
| しきい値行 | `bucket0_floor` | 数値 | 行が宣言する場合 | 非有限は不備（FR2） |
| しきい値行 | `bucket0_1_sum_floor` | 数値 | 行が宣言する場合 | 非有限は不備（FR2） |
| `tier_decision.confidence` のエントリ | バケット "0"-"3" | 任意 | × | `score.probabilities` にあるバケットだけをそのまま転記（FR4） |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- 境界の修正で、評価器にしきい値の数値リテラルや数値の既定値を持ち込まない（NFR1）。
- テストは標準ライブラリだけを使う（NFR3）。

### 9.2 ビジネス上の制約
- プラグインの version は変えない（NFR4）。

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/decide-tier-nonfinite-rule-guard/**`
- `test-docs/decide-tier-nonfinite-rule-guard/**`

`feature-docs/decide-tier-nonfinite-rule-guard/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/decide-tier-nonfinite-rule-guard/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/decide-tier-nonfinite-rule-guard/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/decide-tier-nonfinite-rule-guard/` ディレクトリを生成しないが、宣言された `test-docs/decide-tier-nonfinite-rule-guard/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1）: `probability_sum_tolerance` を `.nan` にしたルール表で確率 {0:0.9,1:0.9,2:0.9,3:0.9} を判定すると full / `fallback_matrix:malformed_input` になり、reason に `probability_sum_tolerance` を含む。`.inf`、`-.inf`、負の有限値（例: -0.01）でも結果は同じになる。
- [ ] AC2（FR2）: `bucket0_floor` を `.nan` にしたルール表で確率 {0:0,1:0,2:0,3:1.0} を判定すると full / `fallback_matrix:malformed_input` になり、reason に `bucket0_floor` を含む。下限が +inf / -inf のときや、`bucket0_1_sum_floor` が非有限のときも full になり、reason にその項目名を含む。
- [ ] AC3（FR3）: 既定のルール表で確率 {0:0.80,1:0.18,2:0,3:0} を判定すると `threshold_rows:minimal` になる。合計 0.98 と 1.02 の入力は検証を通り、合計 0.97 と 1.03 の入力は full / `fallback_matrix:malformed_input` になって、reason に合計を含む。
- [ ] AC4（FR4）: create-spec-phase.md の対応表に FR4 の転記規則が書かれている。phase-state.md の tier decision persistence 節と SKILL.md の Step A 手順 8 は、その表を引用していて、規則と食い違う記述が無い。
- [ ] AC5（FR5）: decide-tier.py の docstring と tier-rules.yaml のコメントに、非有限・負の許容誤差と非有限の下限を不備として扱うことが書かれている。
- [ ] AC6（NFR1, NFR2, NFR3, NFR5）: `python3 -m unittest discover -s tests` がすべて通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 異常系 TS-1（AC1）: tolerance を `.nan` / `.inf` / `-.inf` / `-0.01` にした各ルール表で確率 0.9×4 を判定すると、どれも full / malformed_input になり、reason に `probability_sum_tolerance` を含む。non-vacuity として、既定表では同じ確率が合計超過で拒否され、その reason に合計が出ることを確かめる。
- [ ] 異常系 TS-2（AC2）: minimal 行の `bucket0_floor` を nan / +inf / -inf にした各ルール表で確率 {0:0,1:0,2:0,3:1.0} を判定すると、full / malformed_input になり、reason に `bucket0_floor` を含む。reduced 行の `bucket0_1_sum_floor` が nan で、minimal に一致しない入力のときも、full になり、reason にその項目名を含む。non-vacuity として、改変していない表では同じ入力が `threshold_rows:full` になることを確かめる。
- [ ] 境界値 TS-3（AC3）: 既定表で {0:0.80,1:0.18,2:0,3:0} が `threshold_rows:minimal` になる。合計 0.98 と 1.02 の入力が検証を通り、0.97 と 1.03 の入力が full / malformed_input になって reason に合計を含む。
- [ ] 異常系 TS-4（AC1, AC2, AC3）: TS-1 と TS-2 のいずれか 1 件を、一時ファイルのルール表を引数に渡して CLI で実行し、終了コード 0 と、非有限トークンを含まない厳格な JSON の出力を確かめる。
- [ ] 正常系 TS-5（AC4）: create-spec-phase.md の対応表の節に、欠けたバケットを埋めないこと、および probabilities が無いかマッピングでないときは空のマッピングにすることが書かれていて、既存の固定文言も残っている。phase-state.md と SKILL.md 手順 8 が対応表を引用している。
- [ ] 正常系 TS-6（AC5, AC6）: `python3 -m unittest discover -s tests` を実行し、全件が通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 非有限 | NaN / +Infinity / -Infinity |
| ルール表の不備 | tier を full、decided_by を `fallback_matrix:malformed_input` とし、reason に該当する項目名を含める扱い |
| バケット | 判定スコアの確率の区分 "0"-"3" |

## 14. 確認事項

### 14.1 確認済み事項
該当なし

### 14.2 未確認・保留事項
なし

### 14.3 前提
- asm.fr4-present-buckets-verbatim: FR4 の転記規則は「あるバケットだけそのまま転記」とする。無いバケットは埋めない。probabilities が無いかマッピングでないときは空のマッピングにする。bases エントリ 1 件につき confidence エントリ 1 件を保つ。規則は create-spec-phase.md の対応表が持ち、phase-state.md と SKILL.md 手順 8 はそれを引用する。
- asm.scope-negative-floor: 有限で負の下限、[0,1] の外にある有限の下限、1 以上などの大きすぎる有限の許容誤差は、今回のルール表の不備に含めない。対象は、非有限の許容誤差、負の許容誤差、非有限の下限の 3 つに限る。
- asm.lazy-floor-check: 非有限の下限は、到達した行でだけ不備として検出する。これは既存の「欠落・非数値の下限」と同じ扱いになる。到達しなかった下の行の不備は検出せず、ルール表全体を事前に検証する処理も足さない。
- asm.row-sum-floor-unchanged: 丸め誤差の修正は、4 バケットの合計と 1 の差の比較だけを対象にする。しきい値行の比較（`value < floor`。`bucket0_1_sum_floor` の 2 バケット和を含む）は変えない。
- asm.no-numeric-literal: 境界の修正で、評価器にしきい値の数値リテラルや数値の既定値を持ち込まない。
- asm.zero-tolerance-valid: `probability_sum_tolerance` が 0 のときは、正しい値として扱う。

## 15. 参考資料

該当なし
