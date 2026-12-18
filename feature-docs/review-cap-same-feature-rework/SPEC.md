# Feature: review-cap-same-feature-rework

## Overview

batch モードの review が rework 上限に達して critical / high の指摘が残ったとき、
その指摘を main から始まる別タスクにせず、同じ feature の rework として
同じ integration ブランチでマージ前に直す。あわせて、residual_critical_high が
deferred を数えない不具合と、1 回の実行の中で同じ指摘が 2 回起票される不具合を直す。
要件は REQUIREMENTS.md を参照する。

## Objectives

- batch 実行が rework 上限に達して critical / high が残ったとき、その指摘を同じ feature の rework として、マージ前に同じ integration ブランチで直す。
- 指摘を残したまま main にマージする経路を作らない。dispatcher の unresolved_findings の判定はそのまま残す。
- residual_critical_high が deferred を数えず 0 と記録される不具合と、1 回の実行の中で同じ指摘が 2 回起票される不具合を直す。

## User Stories

### US1: rework 上限で止まり、同じ feature で直す
batch 実行の利用者として、rework 上限で critical / high が残ったとき、同じ feature の rework として次回起動で直したい。そうすれば、main から始まる直せない別タスクにならない。

**Acceptance Criteria:**
- [ ] AC1（FR1）: batch モードが rework 上限に達して critical / high が残ったとき、review は完了しない。実行は同じ feature の rework として続けられる形で止まる。
- [ ] AC2（FR2, FR3）: 停止の次の起動（feature 名での再開）で、残った指摘から作った rework タスクが同じ feature に加わり、同じ integration ブランチで実装・review・verify を進む。

### US2: 同じ指摘の rework に上限を設ける
batch 実行の利用者として、同じ指摘を際限なく rework し続けないようにしたい。

**Acceptance Criteria:**
- [ ] AC3（FR4）: 同じ指摘を際限なく rework し続けないための上限がある。

### US3: 残った指摘を別タスクにせず、二重起票もしない
batch 実行の利用者として、残った critical / high を main から始まる別タスクにしたくない。同じ指摘が 2 回起票されるのも避けたい。

**Acceptance Criteria:**
- [ ] AC4（FR5）: 残った critical / high の指摘は、main から始まる別の Notion タスクとして起票されない。
- [ ] AC6（FR7）: 1 回の実行の中で、同じ指摘は 2 回起票されない。

### US4: residual_critical_high を正しく記録する
batch 実行の利用者として、ラウンド記録の residual_critical_high が実際に残っている件数を示すようにしたい。

**Acceptance Criteria:**
- [ ] AC5（FR6）: ラウンド記録の residual_critical_high は、deferred を含め、残っている critical / high の件数と等しい。

### US5: 今の記述を先にテストで固定する
em-workflow の開発者として、今の記述を先にテストで固定してから振る舞いを変えたい。

**Acceptance Criteria:**
- [ ] AC7（FR8）: 今の記述にあるケースを先にテストに書き、実装前にその失敗を確かめる。

## Technical Requirements

### Functional Requirements
- **FR1:** rework 上限で review を完了にしない（状態: assumed）。batch モードで、review が今回の起動での rework 上限に達し、critical / high の指摘が残っているとき、orchestrator はその指摘を deferred にせず、review ステップを completed にしない。次回起動で同じ feature の rework を始められる状態（workflow.yaml とラウンド記録）をコミットし、ターンを終える。
- **FR2:** 同じ feature を再開できる停止結果（状態: assumed）。FR1 の停止で出す batch 構造化結果は、受け手の契約が同じ feature をその feature 名で再起動するものにする（前提 A1: state phase_done / reason none / step review）。
- **FR3:** 次回起動での同じ feature の rework（状態: assumed）。feature 名で次に起動されたとき、orchestrator は止まったラウンドの残った critical / high の指摘を渡して rework-planner を呼ぶ。合成された rework タスクは同じ feature に加わり、同じ integration ブランチで implement・review・verify を通る。順序と不変条件は references/rework-task-synthesis.md の Section 10/11 にある review 起因の rework に、変えずに従う。前回の起動で使い切った起動ごとの rework カウンタは、この rework を妨げない。
- **FR4:** 同じ指摘の rework 上限（状態: assumed）。同じ指摘（stable_id）に対する同じ feature の rework には上限を設ける。上限に達したら、人の判断が要る状態で止まる。別タスクも起票せず、マージにも進まない。さらに、1 つの feature の review 起因の自動 rework には総上限を設ける（A7）。
- **FR5:** 残った critical / high を別タスクにしない（状態: assumed）。同じ feature の rework に回る残った critical / high の指摘は、Phase R4 の triage 起票を含め、em-workflow のどの起票経路でも、main から始まる別の Notion タスクとして起票しない。
- **FR6:** residual_critical_high の数え方を正す（状態: ok）。ラウンド記録（reviews/roundN.yaml）と workflow.yaml の review ブロックの residual_critical_high は、deferred を含め、残っている critical / high の指摘の件数と等しくする。今ある除外はそのまま残す（fixed、declined、resolution_reason が 'unverified' で始まる unresolved）。この数え方の変更の後も対話モードの明示的な受け入れの経路が完了できるように、完了ゲートの文言を書き直す。
- **FR7:** 1 回の実行の中で二重起票しない（状態: ok）。1 回の実行の中で、同じ指摘（stable_id）を 2 回起票しない。
- **FR8:** 今の記述を先にテストで固定する（状態: ok）。実装の前に、今の記述にあるケース（上限での defer の振る舞い、residual_critical_high の数え方、triage 起票の扱い）を tests/ にテストとして書き、新しい振る舞いのテストが先に失敗することを確かめる。

### Non-Functional Requirements
- **NFR1:** scripts/merge-preflight.py の判定（unresolved_findings: RESOLVED は fixed と declined。deferred は未解決）は変えない。
- **NFR2:** critical / high が残ったまま main にマージする経路、またはマージできる状態を開く経路を足さない。
- **NFR3:** この feature では loop-develop（dispatcher）を変えない。変更が要るときは別タスクとして切り出す。
- **NFR4:** テストは Python 標準ライブラリの unittest だけを使い、tests/test_*.py に置く（test/README.md）。
- **NFR5:** プラグインの version は触らない（.claude/rules/core-plugin-version-bump.md: GitHub Actions が patch を上げる）。
- **NFR6:** 対話モードの review の振る舞い（もう 1 ラウンド / rework / 明示的な受け入れ）は変えない。ただし、両モードが共有する FR6 の数え方は除く。

## Implementation Approach

### Architecture

UI・API・データベースを持たない。em-workflow の batch review フェーズの振る舞いと
文書（review-phase.md、batch-mode.md、workflow-schema.md、skills/develop/SKILL.md、
必要なら scripts/next-action.py）の変更になる。

### 前提（requirements_analysis の assumptions）

- **A1:** FR1 の停止は state phase_done / reason none / step review を出す。batch-terminal-line.md の 'Field values'（state の項目）の受け手の契約は、phase_done を見た受け手が同じ feature をその feature の値で再起動すると既に書いているので、loop-develop の変更は要らない。新しい停止理由コードは足さず、13 個のコードはそのまま残す。phase_done の発行条件に「review の rework 待ち」による中断を加える。
- **A2:** 起動ごとの自動 rework 1 回の制限は残す（起動の中だけ）。batch.review_rework_count は、適用した回数の累計として残す。batch.review_rework.finding_counts（stable_id → 適用回数）を加え、同じ指摘の上限は 2 とする。検証済みの rework パッチを適用したときだけ、対象の id ごとに 1 回ずつ増やす。未設定の対応は空として読む。
- **A3:** 残った stable_id が同じ指摘ごとの上限（または総上限）に達しているときは、review を failed として書き（workflow のステップと review ブロック）、指摘は unresolved のまま残し、上限の理由と stable_id を記録して、stop-condition-3 / step_needs_intervention で止まる。Phase R4 の triage 起票は rework の対象の指摘を除く。
- **A4:** 上限での停止時、workflow[review].status は in_progress のまま、review.needs_rework は true にし、rework 待ちの記録（対象のラウンド番号）を残す。次回起動の review フェーズは、新しいラウンドを始める前にそれを読み、対象ラウンドの未解決の critical / high から rework-planner を呼ぶ。記録は、検証済みの rework パッチを適用したときに消費する（そのコミットは --once の区切り）。
- **A5:** triage 起票（review-phase.md の Phase R4）は、同じ feature の rework に回る critical / high の指摘を除く。その集合に入らない脆弱性の指摘は、今の起票を続ける。
- **A6:** 完了時の 3 件の起票は、em-workflow の記述された経路（Step C）に無い。batch-mode.md に書かれた「外部サービスがそのレポートを読んで後続タスクを切り出す」によって、外部サービスが実行レポートから切り出した後続タスクと推定する。em-workflow は critical / high を残したまま Step C に着かないことで重複を解く（FR1 / FR4）。それ以上の dispatcher 側の変更は別タスクにする。
- **A7:** 総上限を加える。1 つの feature の review 起因の自動 rework は、適用した回数の累計で 3 回までとする。3 回以上で critical / high が残っていれば、同じ指摘の上限と同じ介入停止にする。2 つの上限は、起動ごとの中断の判定より先に評価する。
- **A8:** A2 に統合した（カウンタの形）。

### Data Flow

```
review ラウンド（batch）
  → rework 上限に到達、critical / high が残る
      → 同じ指摘の上限・総上限に達している
          → review を failed、指摘は unresolved、stop-condition-3 / step_needs_intervention（A3, A7）
      → どちらの上限にも達していない
          → review は in_progress、needs_rework true、rework 待ちの記録を残してコミット（A4）
          → state phase_done / reason none / step review で停止（A1）
          → 次回起動（feature 名）: rework-planner → rework タスク追加 → implement → review → verify（FR3）
```

### Data Schema

| 位置 | 項目 | 説明 |
|------|------|------|
| workflow.yaml の batch ブロック | review_rework_count | 適用した rework 回数の累計（A2）。総上限 3 の判定に使う（A7） |
| workflow.yaml の batch ブロック | review_rework.finding_counts | stable_id → 適用回数。同じ指摘の上限 2。未設定は空として読む（A2） |
| ラウンド記録 / review ブロック | residual_critical_high | deferred を含め、残っている critical / high の件数（FR6） |
| rework 待ちの記録 | 対象ラウンド番号 | FR1 の停止で残し、検証済みの rework パッチの適用で消費する（A4） |

### Dependencies

**Internal Dependencies:**
- references/batch-terminal-line.md: 停止結果の形式と受け手の契約（A1）
- references/rework-task-synthesis.md: review 起因の rework の順序と不変条件（Section 10/11。FR3）
- scripts/next-action.py: LINEAGE_CAP、evaluate()（A2, A3）
- scripts/merge-preflight.py: unresolved_findings の判定（変えない。NFR1）

**External Dependencies:**
- なし（テストは Python 標準ライブラリの unittest だけ。NFR4）

## Declared Change Set

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の
各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

フィーチャー固有のパスに加えて、次の 2 つのワークフロー生成エントリを
デフォルトで宣言に含める。

- `feature-docs/review-cap-same-feature-rework/**`
- `test-docs/review-cap-same-feature-rework/**`

`feature-docs/review-cap-same-feature-rework/**` に含まれるもの: `REQUIREMENTS.md`、
`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、
`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが
生成するデザイン成果物。生成主体は各フェーズドキュメントおよび
`references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/review-cap-same-feature-rework/**` に含まれるもの:
`test-docs/review-cap-same-feature-rework/{T}.tests.yaml`（タスクごとのテスト記録）。
生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

この 2 つのデフォルトエントリは、SPEC 作成者が明示的に除外しない限り宣言に含まれる。
除外は意図的な絞り込みであり、記載漏れによる省略ではない。

この宣言はスーパーセット（superset）の主張であり、検証時に観測した実際の変更集合は
宣言に含まれる（CONTAINED IN）必要がある。等しい必要はない。implement タスクを
1 つも生成しないフィーチャーは `test-docs/review-cap-same-feature-rework/`
ディレクトリを生成しないが、宣言された `test-docs/review-cap-same-feature-rework/**`
は依然として正しい。実際には生成されないパスが宣言されていても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: 今の記述の固定（AC7 / FR8） - review-phase.md の Phase R5 にある上限での defer の文、batch-mode.md の review.residual-critical-high の行、triage 起票の時点での defer の扱いを固定するテスト。既存のテスト（test_review_summary_status_write / test_step_c_verify_failed_default / test_batch_quiet_output_phase_wiring / test_sca_axis_triage_timing）から始め、新しい記述に書き直す。実装前に、新しいアサーションが失敗することを確かめる。
- [ ] TS-2: 上限での停止の記述（AC1, AC4 / FR1, FR5） - review-phase.md の batch の上限の段落と batch-mode.md の review.residual-critical-high の行が、(a)「deferred にしてステップを完了する」とも review ステップが完了するとも書いていない、(b) 同じ feature の rework での停止を書いている、(c) 残った指摘を起票する指示を含まない。
- [ ] TS-3: 次回起動での rework の記述（AC2 / FR2, FR3） - 文書（review-phase.md / skills/develop/SKILL.md、scripts/next-action.py が変わるならそれも）が、次回起動で止まったラウンドの残った指摘から rework-planner を呼び、同じ integration ブランチで implement・review・verify を進むことを書いている。next-action.py がこれを決めるなら、test_next_action の行で停止後の workflow.yaml の状態に対する判定を固定する。
- [ ] TS-4: 同じ指摘の上限（AC3 / FR4） - 同じ stable_id が上限に達したとき、定めた停止（前提 A3: review failed から stop-condition-3 / step_needs_intervention）になり、起票もマージもしない。上限の手前と上限ちょうどの境界の行を置く。
- [ ] TS-5: residual_critical_high の定義（AC5 / FR6） - residual_critical_high の定義（review-phase.md の Phase R5 と workflow-schema.md の review ブロック）が deferred の critical / high を数え、除外の集合（fixed / declined / unverified の unresolved）を書いている。あわせて、完了ゲートの文言が対話モードの明示的な受け入れの経路を完了させることを確かめる。
- [ ] TS-6: triage 起票の除外と重複排除（AC6, AC4 / FR7, FR5） - triage 起票が同じ feature の rework に回る critical / high の指摘を除き、1 回の実行の中の起票が stable_id で重複排除されている。

### Integration Tests
- [ ] TS-7: 回帰（AC1, AC2 / FR1, FR2, FR3） - tests/test_batch_stop_contract.py と tests/test_next_action.py が通り続け、FR1 の停止の停止結果が batch-terminal-line.md の形式に合う。

### E2E Tests
**Existing E2E tests**: なし
**Run command**: 検出なし
- [ ] Existing E2E tests pass without regression

## Security Considerations

該当なし（認証・入力・データ保護を扱わない）。

## Error Handling

### Error Codes

新しい停止理由コードは足さない。13 個のコードはそのまま残す（A1）。

| 状況 | 停止 |
|------|------|
| rework 上限に達し、critical / high が残り、どちらの上限にも達していない | state phase_done / reason none / step review（A1） |
| 同じ指摘の上限（2）または総上限（3）に達している | review failed、stop-condition-3 / step_needs_intervention（A3, A7） |

### Error Flow

```
上限の評価（同じ指摘の上限・総上限） → 起動ごとの中断の判定（A7 の順序）
```

## Performance Optimization

該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし（status: tbd の要件は無い）

## References

- REQUIREMENTS.md: feature-docs/review-cap-same-feature-rework/REQUIREMENTS.md
- em-workflow/references/batch-terminal-line.md
- em-workflow/references/rework-task-synthesis.md
- em-workflow/references/review-phase.md
- em-workflow/references/batch-mode.md
- em-workflow/references/workflow-schema.md
- em-workflow/skills/develop/SKILL.md
- em-workflow/scripts/next-action.py
- em-workflow/scripts/merge-preflight.py
