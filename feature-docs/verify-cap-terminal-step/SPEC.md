# Feature: verify-cap-terminal-step

## Overview

`em-workflow/references/batch-terminal-line.md` の `## Field values` の `step` の項目に、停止点 `verify-rework-cap` の停止は `step` `verify` を取るという例外と、その例外が `no-step` の番兵の規則より優先されることを書く。Step C を実行するターンの記述に cap 到達走行（`verify`）を加える。`em-workflow/skills/develop/SKILL.md` の記述は変えず、2 つの文書の値の一致を確かめるテストを追加する。

要件の詳細は `feature-docs/verify-cap-terminal-step/REQUIREMENTS.md` を参照する。

## Objectives

- verify の rework 上限に達して batch 走行が止まったとき（停止点 `verify-rework-cap`）、batch 構造化結果の `step` の値が `em-workflow/references/batch-terminal-line.md` と `em-workflow/skills/develop/SKILL.md` で同じで、その値は `verify` である。
- 契約が `no-step` の番兵の規則と `verify-rework-cap` の例外の優先順位を 1 つに定め、cap 到達走行について読み手が読み取る `step` の値が 1 つになる。

## User Stories

### US1: cap 到達走行の step の値を 1 つに読める
batch 構造化結果の読み手として、cap 到達走行の `step` の値を契約から 1 つに読み取りたい。

**Acceptance Criteria:**
- [ ] AC-1: batch-terminal-line.md の `## Field values` の `step` の項目を読むと、`verify-rework-cap` の停止の `step` の値として `verify` が得られる。（FR1）
- [ ] AC-2: `step` の項目が、`verify-rework-cap` の例外が `no-step` の番兵の規則より優先されると書いている。（FR2）
- [ ] AC-3: Step C の非対称の記述が 3 つの結果を挙げている。通常の完了は `retrospect`、`step-c-abort` は `no-step`、cap 到達走行は `verify`。（FR3）

### US2: 契約と SKILL.md が一致する
batch 構造化結果の読み手として、cap 到達走行の `step` の値が契約と SKILL.md で同じであってほしい。

**Acceptance Criteria:**
- [ ] AC-4: 契約と SKILL.md が、cap 到達走行について同じ `step` の値 `verify` を与え、再現手順で食い違いが出なくなっている。（FR1、FR5）

### 全体

**Acceptance Criteria:**
- [ ] AC-5: 新しいテストが 2 つの文書にわたって `verify-rework-cap` の `step` の値を確かめ、否定の確認を持つ。`python3 -m unittest discover -s tests` が通り、4 つの `no-step` の集合を含む既存の確認の期待は変わらない。（FR4、FR6、NFR1、NFR2）

## Technical Requirements

### Functional Requirements
- **FR1:** 契約に verify-rework-cap の step の例外を書く。`em-workflow/references/batch-terminal-line.md` の `## Field values` の `step` の項目に、停止点 `verify-rework-cap` に結び付いた停止は `step` `verify` を取ると書く。この走行が retrospect と Step C を経て、Step B の外である Step C の後に結果を出す場合でも、この値を取る。
- **FR2:** 例外は no-step の規則より優先される。同じ項目に、`verify-rework-cap` の例外が `no-step` の番兵の規則（「そのターンで step を実行していない、または停止が Step B の外で起きる」の条件）より優先されると書く。それ以外のすべての停止では、`no-step` の条件がこれまでどおり適用される。
- **FR3:** Step C の非対称の記述に cap 到達走行を含める。Step C を実行するターンについての記述（現在: 通常の完了は `retrospect`、`step-c-abort` は `no-step`）に、cap 到達走行も挙げる。cap 到達走行は `verify` で、その値をどの規則が決めるかも書く。
- **FR4:** no-step の停止点の集合を変えない。`verify-rework-cap` は `no-step` の停止点ではない。契約が挙げる `no-step` の停止点は `stop-condition-6`、`step-a-abort`、`step-c-abort`、`stop-condition-4` の 4 つのままとする。`tests/test_batch_stop_contract.py` の既存の取り出し（`_extract_no_step_stop_points` を `NO_STEP_STOP_POINTS` と比べる）は、引き続きこの 4 つだけを返す。新しい文言がその取り出しの読む範囲に入る場合は、文言を別の場所に置くか取り出しを変えるかのどちらかで、結果を 4 つに保つ。どちらの場合も、期待する集合は増やさない。
- **FR5:** SKILL.md の記述を保ち、契約と一致させる。`em-workflow/skills/develop/SKILL.md` の「バッチ構造化結果」にある cap 到達走行の記述「cap 到達走行の実行した step は verify である」を保ち、契約と一致させる。SKILL.md には、これまでどおり理由コードの文字列を再掲しない。
- **FR6:** verify-rework-cap の step の値の回帰テスト。`tests/` の下の unittest が、batch-terminal-line.md が `verify-rework-cap` に割り当てる `step` の値と、SKILL.md が cap 到達走行について書く値を読む。2 つの値が異なるとき、契約が例外を書いていないとき、契約が例外の `no-step` の規則に対する優先を書いていないときに失敗する。

### Non-Functional Requirements
- **NFR1 - 既存の文言:** 既存のテストが確かめている次の文言をそのまま残す。'names the step EXECUTED in that turn'、'take precedence over the general rule'、'the seven `workflow.yaml` step ids (...)' とその後に続く 'single sentinel `no-step`'、'When `state` is `completed` the value is always `retrospect`'、1 つの物理行にある '`no-step` applies whenever'、'no `workflow.yaml` step was executed in that turn, or the stop occurs outside Step B'、'examples, not an exhaustive list'、'`stop-condition-4` stop takes `no-step` when no step was executed in that turn'、'otherwise the general rule applies'、'raised in Step A.5'、'command-approval refusal-pattern hard fail'、'Step C is not a `workflow.yaml` step'、'normal completion is `retrospect`'、'`step-c-abort` is `no-step`'。
- **NFR2 - 否定の確認:** 新しいテストの照合ごとに、変更前の実際の文言（それ以外は正しい形）から作った否定の確認と、空振りでないことの確認を置く。`tests/test_batch_stop_contract.py` の既存の慣習に従う。
- **NFR3 - テスト:** テストは Python 標準ライブラリの `unittest` だけを使い、`tests/test_*.py` に置き、test/README.md の命名の決まりに従う。
- **NFR4 - version:** プラグインの version は変更しない。patch を上げるのは Actions が行う。
- **NFR5 - 文書の秘匿:** フィーチャーの文書に、Notion の URL とホームディレクトリの下の絶対パスを含めない。

## Implementation Approach

### Architecture

**System Architecture:**
該当なし（契約文書とテストの変更）

**Component Diagram:**
```
em-workflow/references/batch-terminal-line.md
  └── ## Field values
        ├── step の項目 ── verify-rework-cap の例外（FR1）と no-step の規則に対する優先（FR2）
        └── Step C を実行するターンの記述 ── cap 到達走行は verify（FR3）

em-workflow/skills/develop/SKILL.md（変更しない、FR5）
  └── バッチ構造化結果 ── 「cap 到達走行の実行した step は verify である」

tests/
  ├── test_batch_stop_contract.py ── _extract_no_step_stop_points が 4 つのまま（FR4）
  └── 新しいテスト ── 契約と SKILL.md の verify-rework-cap の step の値（FR6）
```

### Data Flow

```
停止点 verify-rework-cap の停止
  → verify-rework-cap の例外を適用（FR1、no-step の規則より優先、FR2）
  → step = verify
それ以外の停止
  → これまでどおりの規則（no-step の条件を含む、FR2）
```

### 前提

- A1（取り消し可）: 修正は、`step` の値の規則を持つ batch-terminal-line.md で行う。SKILL.md の既存の記述はすでに正しく、文言はそのまま残す。
- A2（取り消し可）: 例外は `verify-rework-cap` に結び付いた停止だけに適用する。`step-c-abort` は、cap 到達走行の中で起きたものも含めて `no-step` のままで、その結び付きはこのフィーチャーでは変えない。
- A3（取り消し可）: 例外は、停止理由コードの集合、Stop point coverage の表、`step` の値の定義域、`state` `completed` → `retrospect` の規則を変えない。
- A4（取り消し可）: `tests/test_batch_stop_contract.py` が確かめる 4 つの `no-step` の停止点の集合は、保つべき不変条件とする。

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/skills/develop/SKILL.md`: 一致を確かめる相手。変更しない（FR5）。
- `tests/test_batch_stop_contract.py`: `_extract_no_step_stop_points` と `NO_STEP_STOP_POINTS`（FR4）、否定の確認の慣習（NFR2）。

**External Dependencies:**
- Python 標準ライブラリ unittest（NFR3）

### File Structure

変更するもの:
```
em-workflow/references/batch-terminal-line.md   # step の項目、Step C を実行するターンの記述
```

追加するもの: FR6 のテスト（`tests/test_*.py`、ファイルの配置は計画で決める）。

FR4 で取り出しを変える方法を選んだ場合だけ変更するもの: `tests/test_batch_stop_contract.py`（`NO_STEP_STOP_POINTS` の期待は変えない）。文言の置き場所と取り出しの変更のどちらにするかは計画で決める。

変更しないもの: `em-workflow/skills/develop/SKILL.md`、プラグインの version。

## Declared Change Set

フィーチャー固有のパスは手で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/verify-cap-terminal-step/**`
- `test-docs/verify-cap-terminal-step/**`

`feature-docs/verify-cap-terminal-step/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` で、この節は引用のみでルールは再掲しない。

`test-docs/verify-cap-terminal-step/**` に含まれるもの: タスクごとのテスト記録 `test-docs/verify-cap-terminal-step/{T}.tests.yaml`。生成主体は `implement-phase.md` で、この節は引用のみでルールは再掲しない。

この 2 つのデフォルトの項目は、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載がないことを除外とはみなさない。除外は意図的で明示的な絞り込みとする。

この宣言はスーパーセットの主張で、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要があり、等しい必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/verify-cap-terminal-step/` ディレクトリを生成しないが、宣言した `test-docs/verify-cap-terminal-step/**` はその場合も正しい。生成されないパスを宣言していても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: 契約の `step` の値（AC-1） - `## Field values` の `step` の項目が `verify-rework-cap` に割り当てる `step` の値を取り出し、`verify` と等しいことを確かめる。
- [ ] TS-2: 優先順位（AC-2） - `step` の項目が、例外の `no-step` の番兵の規則に対する優先を書いていることを確かめる。
- [ ] TS-3: SKILL.md との一致（AC-4） - 契約から取り出した値が、SKILL.md が cap 到達走行について書く値（「cap 到達走行の実行した step は verify である」）と等しいことを確かめる。

### Integration Tests
該当なし

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-4: 否定の確認（AC-5） - 条件に基づく `no-step` の文言を持ち、cap の例外を持たない、変更前の実際の `step` の項目が、TS-1 と TS-2 の照合で拒否されることを確かめる。空振りでないことの確認で、この項目がそれ以外は正しい形であることを示す。

### 回帰
- [ ] TS-5: 既存の確認（AC-5） - 現在の契約に対する `_extract_no_step_stop_points` が、引き続き 4 つの `NO_STEP_STOP_POINTS` と等しく、スイート全体が通る。

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 該当なし
- **Data Protection:** フィーチャーの文書に、Notion の URL とホームディレクトリの下の絶対パスを含めない（NFR5）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 失敗 | 条件 | 対応 |
|------|------|------|
| 値の食い違い | 契約と SKILL.md の cap 到達走行の `step` の値が異なる | FR6 のテストが失敗する |
| 例外の記述がない | 契約が `verify-rework-cap` の例外を書いていない | FR6 のテストが失敗する |
| 優先順位の記述がない | 契約が例外の `no-step` の規則に対する優先を書いていない | FR6 のテストが失敗する |

### Error Flow

```
テストが契約と SKILL.md を読む → 値・例外・優先順位のどれかが欠ける、または食い違う → テストが失敗する
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC-1 から AC-5 を満たす
- [ ] すべての機能要件を実装し、テストしている
- [ ] すべてのテストシナリオが通る

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/verify-cap-terminal-step/REQUIREMENTS.md`
- `em-workflow/references/batch-terminal-line.md`: `## Field values` の `step` の項目
- `em-workflow/skills/develop/SKILL.md`: 「バッチ構造化結果」の cap 到達走行の記述
- `tests/test_batch_stop_contract.py`
