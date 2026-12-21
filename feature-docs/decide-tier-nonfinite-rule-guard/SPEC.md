# Feature: decide-tier-nonfinite-rule-guard

## Overview

ルール表の許容誤差（`probability_sum_tolerance`）が非有限または負のとき、およびしきい値行の下限が非有限のとき、decide-tier.py がルール表の不備として full に倒れるようにする。確率合計と 1 の差が許容誤差ちょうどの入力を丸め誤差で拒否しないようにする。4 バケット揃っていない判定スコアを `tier_decision.confidence` へ転記する規則を create-spec-phase.md の対応表 1 か所に決め、phase-state.md と skills/develop/SKILL.md はそれを引用する。

要件の詳細は `feature-docs/decide-tier-nonfinite-rule-guard/REQUIREMENTS.md` を参照する。

## Objectives

- ルール表の許容誤差や下限が壊れているとき、decide-tier.py が minimal に倒れず（フェイルオープンせず）、full に倒れるようにする
- 確率合計が許容誤差ちょうどの正しい入力を、丸め誤差で拒否しないようにする
- 4 バケット揃っていない判定スコアを `tier_decision.confidence` へ転記する規則を 1 つに決め、関係する 3 文書で食い違わないようにする

## User Stories

ユーザーストーリーは定めない。受け入れ基準は次のとおり。

**Acceptance Criteria:**
- [ ] AC1（FR1）: `probability_sum_tolerance` を `.nan` にしたルール表で確率 {0:0.9,1:0.9,2:0.9,3:0.9} を判定すると full / `fallback_matrix:malformed_input` になり、reason に `probability_sum_tolerance` を含む。`.inf`、`-.inf`、負の有限値（例: -0.01）でも結果は同じになる。
- [ ] AC2（FR2）: `bucket0_floor` を `.nan` にしたルール表で確率 {0:0,1:0,2:0,3:1.0} を判定すると full / `fallback_matrix:malformed_input` になり、reason に `bucket0_floor` を含む。下限が +inf / -inf のときや、`bucket0_1_sum_floor` が非有限のときも full になり、reason にその項目名を含む。
- [ ] AC3（FR3）: 既定のルール表で確率 {0:0.80,1:0.18,2:0,3:0} を判定すると `threshold_rows:minimal` になる。合計 0.98 と 1.02 の入力は検証を通り、合計 0.97 と 1.03 の入力は full / `fallback_matrix:malformed_input` になって、reason に合計を含む。
- [ ] AC4（FR4）: create-spec-phase.md の対応表に FR4 の転記規則が書かれている。phase-state.md の tier decision persistence 節と SKILL.md の Step A 手順 8 は、その表を引用していて、規則と食い違う記述が無い。
- [ ] AC5（FR5）: decide-tier.py の docstring と tier-rules.yaml のコメントに、非有限・負の許容誤差と非有限の下限を不備として扱うことが書かれている。
- [ ] AC6（NFR1, NFR2, NFR3, NFR5）: `python3 -m unittest discover -s tests` がすべて通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 許容誤差の不備検出 — `probability_sum_tolerance` が数値でも、非有限（NaN / +Infinity / -Infinity）または負のときはルール表の不備として扱い、tier を `full`、decided_by を `fallback_matrix:malformed_input` とし、reason に `probability_sum_tolerance` を含める。欠落・非数値のときの既存の扱いは変えない。
- **FR2:** 下限の不備検出 — しきい値行が宣言する下限（`bucket0_floor` / `bucket0_1_sum_floor`）が非有限のときはルール表の不備として扱い、tier を `full`、decided_by を `fallback_matrix:malformed_input` とし、reason に該当する項目名を含める。検出は、欠落・非数値の下限と同じく、上から評価してその行に到達したときに行う。
- **FR3:** 合計の境界値を受理 — 4 バケットの合計と 1 の差が `probability_sum_tolerance` ちょうどの入力は、検証を通す（既定表で合計 0.98 と 1.02）。浮動小数の丸め誤差で境界ちょうどの入力を拒否しない。許容誤差を超える入力（既定表で合計 0.97 と 1.03）は、これまでどおり full / `fallback_matrix:malformed_input` とし、reason に合計を含める。
- **FR4:** 欠損バケットの confidence 転記規則 — `tier_decision.confidence` の各エントリには、対応する `bases` エントリの `score.probabilities` にあるバケット "0"-"3" だけを転記する。値は数値でないものも含めてそのまま写す。無いバケットは埋めずに無いままにする。`probabilities` が無いか、マッピングでないときは、その basis の confidence の値を空のマッピングにする。`bases` エントリ 1 件につき confidence エントリ 1 件という対応は保つ。schema_version 1 の記録（`score` ではなく `probabilities` と綴る）にも同じ規則を当てる。この規則は create-spec-phase.md の Tier-decision record mapping 表が持ち、phase-state.md の tier decision persistence 節と skills/develop/SKILL.md の Step A 手順 8 は、その表を引用する。
- **FR5:** 説明文の更新 — decide-tier.py の docstring（ルール表の不備の説明）と、tier-rules.yaml の `probability_sum_tolerance` / `threshold_rows` のコメントに、FR1 と FR2 の不備の扱いを反映する。

### Non-Functional Requirements
- **NFR1 - 評価器に数値リテラルを持たせない:** 評価器には、しきい値の数値リテラルも数値の既定値も持たせない。`row.get(<member>, <数値>)` の形を使わず、同じ行で confidence の直後に比較演算子を書かない（既存テストの検査対象）。
- **NFR2 - CLI の出力:** CLI はどの入力でも終了コード 0 で終わり、厳格な JSON を 1 行出力する。非有限値に触れる理由文でも、NaN / Infinity のトークンを出力しない。
- **NFR3 - テストの作法:** テストは tests/ 配下で標準ライブラリだけを使い、`python3 -m unittest discover -s tests` で見つかるようにする。本物の tier-rules.yaml は変えず、メモリ上の辞書か一時ファイルのルール表を使う。文字列照合を使うテストには、否定の証明と non-vacuity guard を付ける。
- **NFR4 - version:** プラグインの version は変えない。
- **NFR5 - 既存テスト:** 既存の tier 関連テスト（test_decide_tier_final_score / test_tier_evaluator_contract / test_tier_rules / test_tier_record_schema_v2）は、変更せずに通る。

## Implementation Approach

### Architecture

**Component Diagram:**
```
tier-rules.yaml（ルール表）
   │  probability_sum_tolerance / threshold_rows
   ▼
decide-tier.py（評価器 + CLI）
   ├─ 許容誤差の検証 ........ FR1（非有限・負 → 不備）
   ├─ 4 バケット合計の検証 .. FR3（差が許容誤差ちょうどは受理）
   └─ しきい値行の評価 ...... FR2（到達した行の非有限の下限 → 不備）
   ▼
tier / decided_by / reason（厳格な JSON 1 行、終了コード 0）

create-spec-phase.md の Tier-decision record mapping 表 ── FR4 の転記規則を持つ
   ▲ 引用                          ▲ 引用
phase-state.md                    skills/develop/SKILL.md
（tier decision persistence 節）   （Step A 手順 8）
```

- 不備の結果はどれも tier `full`、decided_by `fallback_matrix:malformed_input`、reason に該当する項目名（FR3 の合計超過では合計）を含める。
- 非有限の下限の検出は、既存の欠落・非数値の下限と同じ経路で、到達した行でだけ行う。ルール表全体を事前に検証する処理は足さない。
- 境界の修正は、4 バケットの合計と 1 の差の比較だけを対象にする。しきい値行の比較（`value < floor`。`bucket0_1_sum_floor` の 2 バケット和を含む）は変えない。
- 境界の修正で、評価器にしきい値の数値リテラルや数値の既定値を持ち込まない（NFR1）。
- `probability_sum_tolerance` が 0 のときは正しい値として扱う。

### Data Flow

```
ルール表 + 判定スコア → decide-tier.py → 許容誤差の検証 → 合計の検証 → しきい値行を上から評価 → JSON 出力
                                         │不備              │超過          │到達した行の下限が不備
                                         └──────────────────┴──────────────┴→ full / fallback_matrix:malformed_input
```

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- tier-rules.yaml: decide-tier.py が読むルール表。本物のファイルはテストで変えない（NFR3）
- 既存の tier 関連テスト（test_decide_tier_final_score / test_tier_evaluator_contract / test_tier_rules / test_tier_record_schema_v2）: 変更せずに通る（NFR5）

**External Dependencies:**
- テストは Python 標準ライブラリだけを使う（NFR3）

### File Structure

変更対象（具体的なパスは create-plan で `workflow.yaml` の各タスクの `files` として確定する）:

```
decide-tier.py                               # FR1, FR2, FR3, FR5（docstring）
tier-rules.yaml                              # FR5（コメント）
em-workflow/references/phases/create-spec-phase.md   # FR4（Tier-decision record mapping 表）
em-workflow/references/phase-state.md        # FR4（tier decision persistence 節の引用）
em-workflow/skills/develop/SKILL.md          # FR4（Step A 手順 8 の引用）
tests/                                       # TS-1〜TS-5 のテスト
```

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/decide-tier-nonfinite-rule-guard/**`
- `test-docs/decide-tier-nonfinite-rule-guard/**`

`feature-docs/decide-tier-nonfinite-rule-guard/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/decide-tier-nonfinite-rule-guard/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/decide-tier-nonfinite-rule-guard/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/decide-tier-nonfinite-rule-guard/` ディレクトリを生成しないが、宣言された `test-docs/decide-tier-nonfinite-rule-guard/**` は依然として正しい。

## Test Scenarios

### Unit Tests
- [ ] TS-1: tolerance を `.nan` / `.inf` / `-.inf` / `-0.01` にした各ルール表で確率 0.9×4 を判定する - どれも full / malformed_input になり、reason に `probability_sum_tolerance` を含む。non-vacuity として、既定表では同じ確率が合計超過で拒否され、その reason に合計が出ることを確かめる。（FR1）
- [ ] TS-2: minimal 行の `bucket0_floor` を nan / +inf / -inf にした各ルール表で確率 {0:0,1:0,2:0,3:1.0} を判定する - full / malformed_input になり、reason に `bucket0_floor` を含む。reduced 行の `bucket0_1_sum_floor` が nan で、minimal に一致しない入力のときも、full になり、reason にその項目名を含む。non-vacuity として、改変していない表では同じ入力が `threshold_rows:full` になることを確かめる。（FR2）
- [ ] TS-3: 既定表で確率の境界を判定する - {0:0.80,1:0.18,2:0,3:0} が `threshold_rows:minimal` になる。合計 0.98 と 1.02 の入力が検証を通り、0.97 と 1.03 の入力が full / malformed_input になって reason に合計を含む。（FR3）
- [ ] TS-5: create-spec-phase.md と引用側の文書を検査する - 対応表の節に、欠けたバケットを埋めないこと、および probabilities が無いかマッピングでないときは空のマッピングにすることが書かれていて、既存の固定文言も残っている。phase-state.md と SKILL.md 手順 8 が対応表を引用している。（FR4）

### Integration Tests
- [ ] TS-4: TS-1 と TS-2 のいずれか 1 件を、一時ファイルのルール表を引数に渡して CLI で実行する - 終了コード 0 と、非有限トークンを含まない厳格な JSON の出力を確かめる。（FR1, FR2, FR3, NFR2）
- [ ] TS-6: `python3 -m unittest discover -s tests` を実行する - 全件が通る。（FR5, NFR1, NFR2, NFR3, NFR5）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- `probability_sum_tolerance` が 0 のときは正しい値として扱う（TS-1 の対象外）。
- 有限で負の下限、[0,1] の外にある有限の下限、1 以上などの大きすぎる有限の許容誤差は、ルール表の不備に含めない。
- 到達しなかった下の行の非有限の下限は検出しない。

### Performance Tests

該当なし

## Security Considerations

- **Input Validation:** ルール表の `probability_sum_tolerance`（非有限・負）と、到達したしきい値行の下限（非有限）を不備として扱い、full に倒す（FR1, FR2）。CLI の出力に NaN / Infinity のトークンを出さない（NFR2）。
- そのほかの観点（認証、認可、データ保護、XSS、SQL インジェクション、CSRF）: 該当なし

## Error Handling

### Error Codes

| 条件 | tier | decided_by | reason に含むもの |
|------|------|------------|-------------------|
| `probability_sum_tolerance` が非有限または負 | full | `fallback_matrix:malformed_input` | `probability_sum_tolerance` |
| 到達した行の `bucket0_floor` が非有限 | full | `fallback_matrix:malformed_input` | `bucket0_floor` |
| 到達した行の `bucket0_1_sum_floor` が非有限 | full | `fallback_matrix:malformed_input` | `bucket0_1_sum_floor` |
| 4 バケットの合計と 1 の差が許容誤差を超える | full | `fallback_matrix:malformed_input` | 合計 |

### Error Flow

```
不備を検出 → tier full / decided_by fallback_matrix:malformed_input → reason に項目名（または合計）→ 厳格な JSON 1 行・終了コード 0
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] FR1〜FR5 が実装され、テストされている
- [ ] TS-1〜TS-6 がすべて通る
- [ ] AC1〜AC6 を満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## References

- 要件定義書: `feature-docs/decide-tier-nonfinite-rule-guard/REQUIREMENTS.md`
