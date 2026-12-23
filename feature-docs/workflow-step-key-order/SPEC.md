# Feature: workflow-step-key-order

## Overview

`workflow-transition.py` が、`workflow.yaml` の `workflow` リストの step entry を、直下の `id` キーがどの行にあっても識別できるようにする。報告された形（create-spec・design・create-plan の step のキーがアルファベット順に並び、それぞれ `- artifacts:` から始まる）でも `--op start` が `write_failed` で止まらず、implement フェーズが始まる。修正は読み手側（`em-workflow/scripts/workflow-transition.py` とそのテスト）だけで行う。要件の詳細は `feature-docs/workflow-step-key-order/REQUIREMENTS.md` を参照する。

## Objectives

- 先頭のキーが `id:` でない workflow step entry を持つ `workflow.yaml`（報告された形: create-spec・design・create-plan の step のキーがアルファベット順で、それぞれ `- artifacts:` から始まる）が `workflow-transition.py --op start` を通り、`write_failed` で止まらずに implement フェーズが始まる。
- この不具合の再発をテストで検出できる。

## User Stories

### US1: キーの並び順によらず implement フェーズを開始できる
目的: 先頭のキーが `id:` でない step entry を持つ `workflow.yaml` でも、`workflow-transition.py --op start` が通り、implement フェーズが始まる。

**Acceptance Criteria:**
- [ ] AC-1（FR1, FR5）: create-spec・design・create-plan の step が `- artifacts:` から始まり（キーはアルファベット順）、implement の step が `- id: implement` から始まる `workflow.yaml` で、`workflow-transition.py --op start` が committed true、stop_reason null を返す。コミットは implement の step を `status: in_progress` にし、`base_commit` が無いか null のときは `base_commit: <取得した tip>` を設定する。
- [ ] AC-2（FR1, NFR1）: AC-1 の実行で、コミットされた `workflow.yaml` が入力と違うのは implement の step で編集・追加した行だけである。キーがソートされた create-spec・design・create-plan の step はバイト単位で同一である。
- [ ] AC-3（FR1）: create-plan の step が `- artifacts:` から始まる `workflow.yaml` で `--op routeback` を実行すると、その step の既存の `status:` 行が `status: needs_update` に置き換わり、step に 2 つ目の `status` キーは追加されない。
- [ ] AC-4（FR2）: implement の step が `- base_commit: <sha>` から始まり、後の直下キーとして `id: implement` を持つ `workflow.yaml` で、`--op start` は既存の `base_commit` を残し（2 つ目の `base_commit` 行は無い）、`status: in_progress` を設定する。`-` の行に `status:` がある step では、`status` を設定する op がその行の値を置き換え、`-` とその後の空白を残す。
- [ ] AC-5（FR3, NFR3）: FR3 に挙げた各形で、`--op start` が stop_reason `write_failed` で止まり、コミットもワークツリーの変更も無い。既存のテスト `test_a_step_item_of_another_form_stops_with_write_failed`（クォート付き id、フローマッピング）は引き続き通る。
- [ ] AC-6（FR4）: `python3 -m unittest tests.test_workflow_transition tests.test_workflow_transition_ops` と `python3 test/run-tests.py` が通る。既存の id が先頭のフィクスチャ（TestBytePreservation のケースを含む）は変えない。

### US2: 再発をテストで検出できる
目的: この不具合の再発をテストで検出できる。

**Acceptance Criteria:**
- [ ] AC-1（FR1, FR5）: US1 の AC-1 と同じ。FR5 のテストは修正前に失敗し（stop_reason `write_failed`）、修正後に通る。

## Technical Requirements

### Functional Requirements
- **FR1:** step entry をキーの並び順によらず読む。`workflow-transition.py` は、`workflow` リストの各 entry を、その entry の直下の `id` キーで識別する。`id` キーの位置は、リスト項目（`-`）の行でも、entry の直下キーのインデントにある後の行でもよい。step entry のインデントにあるリスト項目で、最初のキーが `id` でないものは、もう `unreadable workflow step` にならない。step entry のインデントと entry の直下キーのインデント（ダッシュのインデント + 1 + ダッシュの後の空白）は、`- id:` の行からではなく、リスト項目そのものから求める。
- **FR2:** `-` の行にある直下のキーを読み、その場で編集する。op が読む・設定するキー（例: `base_commit`、`status`）が step の `-` の行に書かれた直下のキーのとき、`workflow-transition.py` はその行から値を読む。編集では `-` とその後の空白を残したまま、そのキーの値をその場で置き換える。そのキーを無いものとして扱うことはなく、同じキーの行を 2 つ目として追加することもない。
- **FR3:** 読めない形はこれまでどおり `write_failed` で止める。次の形は op を `write_failed` で止め、何も書かない: `id` の値がプレーンスカラーでない step（クォート付き、フロー形式など、現在の STEP_ITEM_RE が受け付ける値の形の外にあるもの）、フローマッピングの step 項目（`- {id: ...}`）、直下の `id` キーを持たない step entry、直下の `id` キーを 2 つ以上持つ step entry、`id` キーが直下キーより深くネストした位置にしかない step、または複数行の値の本文の中にしかない step。step id の重複は、これまでどおり `step not found or ambiguous` になる。
- **FR4:** `id` が先頭の `workflow.yaml` での振る舞いは変えない。step entry がすべて `- id:` から始まる `workflow.yaml` では、どの op も変更前とまったく同じバイト列を書く。
- **FR5:** 報告された形の回帰テスト。`tests/test_workflow_transition_ops.py` に、create-spec・design・create-plan の step のキーがアルファベット順に並んだ `workflow.yaml`（それぞれ `- artifacts:` と、その後にインデントしたブロックリスト、続いて `completed_at_commit` / `id` / `skipped_reason` / `status` のキー）で `--op start` を実行するテストを置く。このテストは修正前に失敗し（stop_reason `write_failed`）、修正後に通る。

### Non-Functional Requirements
- **NFR1 - 標準ライブラリと行単位の編集だけ:** `workflow-transition.py` は Python 標準ライブラリだけを import し、`workflow.yaml` を再シリアライズせず行単位で編集する。編集した値の行以外のバイトは、キーがソートされた step も含めてそのまま残す。
- **NFR2 - 読み手側だけの修正:** 変更は `em-workflow/scripts/workflow-transition.py` とそのテストに限る。create-spec フェーズの文書（`references/phases/create-spec-phase.md` の 11 節、`references/workflow-schema.md`）と `em-workflow/hooks/queue_state_core.py` は変更せず、書き手側のキーの並び順のルールは足さない。
- **NFR3 - 出力に workflow.yaml のテキストを出さない:** `workflow.yaml` から読んだテキストを出力しない、という既存のルール（stdout には 4 キーの結果ドキュメントだけ、stderr には固定テキストとパス名だけを出す）を、新しい読み取り経路でも守る。新しく読めない step として扱う場合も含む。

### Assumptions
- **A1:** 書き手側は変えない。`create-spec-phase.md` の 11 節と `workflow-schema.md` にキーの並び順のルールは足さない（`requirement.fix-scope` の回答は `reader_only`）。
- **A2:** 報告された形では、implement の step は `- id: implement` から始まる。タスクの説明ではキーがソートされたのは create-spec・design・create-plan の step だけとされ、オーケストレーターの確認も一致している。報告元の別プロジェクトのファイルはこの dispatch の入力に無く、確認していない。いずれにしても、`workflow-transition.py` での id が先頭でない implement の step は FR2 が扱う。
- **A3:** `em-workflow/hooks/queue_state_core.py` は報告された形の影響を受けず、変更しない。`implement_in_progress` は STEP_ID_RE（`^\s*-\s*id:`）の行だけで現在の step を追う。報告された形では implement より前のキーがソートされた step はどの行にも一致しないため、`- id: implement` までは current_step が None のままになる。その後、最初の `status:` 行（implement の step 自身の行）を取るので、結果は正しい。`workflow_has_unread_form` は `tasks` セクション（タスク id、`tasks:` 行のコメント、その中の 0 桁目のコメント、タスクの status の値）だけを読み、`workflow` の step は読まないため、step のキーの並び順で答えは変わらない。既知の制限（要件ではなく注記）: implement の step 自体が `- id:` から始まらないとき、`implement_in_progress` は False を返す。
- **A4:** `queue-state.py` はこの dispatch の入力に無かった。create-spec が作る空のタスクの形 `tasks: {}` では、`workflow-transition.py` の docstring（ステップ 3）のとおり、start は `queue-state.py` を飛ばす。それ以外の形では `queue_state_core` のタスクセクションの読み取りを通して `workflow.yaml` を読み、これは A3 が扱う。
- **A5:** `id` の値として受け付けるのは、現在の STEP_ITEM_RE が受け付ける形（プレーンスカラー。末尾のコメントは任意）だけである。`id` キーが entry のどの行にあっても同じ。
- **A6:** プラグインの version は手で変えない。これは不具合の修正なので、main への push 時に GitHub Actions が patch を上げる（`.claude/rules/core-plugin-version-bump.md`）。

## Implementation Approach

### Architecture

**System Architecture:**
```
workflow-transition.py --op <op>
  ├── workflow.yaml の workflow リストを行単位で読む（step entry を直下の id キーで識別する: FR1, FR3）
  ├── op が読む・設定するキーを、-  の行を含む直下キーから探す（FR2）
  └── 値の行だけを編集してコミットする（NFR1）
```

**Component Diagram:**
```
em-workflow/scripts/workflow-transition.py   変更する（NFR2）
tests/test_workflow_transition_ops.py        テストを追加する（FR5）
em-workflow/hooks/queue_state_core.py        変更しない（NFR2, A3）
```

### Data Flow

```
workflow.yaml → workflow-transition.py（行単位の読み取りと編集） → コミット
             ← stdout: 4 キーの結果ドキュメント / stderr: 固定テキストとパス名（NFR3）
```

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/queue_state_core.py`: 変更しない。報告された形の影響を受けない（A3）。
- `queue-state.py`: `tasks: {}` の形では start が呼ばない。それ以外の形では `queue_state_core` のタスクセクションの読み取りを通して `workflow.yaml` を読む（A4）。

**External Dependencies:**
- Python 標準ライブラリだけ（NFR1）。

### File Structure

```
em-workflow/
└── scripts/
    └── workflow-transition.py          # 修正対象
tests/
├── test_workflow_transition.py         # 既存のスイート（AC-6）
└── test_workflow_transition_ops.py     # 回帰テストを追加（FR5）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/workflow-step-key-order/**`
- `test-docs/workflow-step-key-order/**`

`feature-docs/workflow-step-key-order/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/workflow-step-key-order/**` covers `test-docs/workflow-step-key-order/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/workflow-step-key-order/` directory at all; the declared
`test-docs/workflow-step-key-order/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
- [ ] TS-1: 報告された形のフィクスチャ（create-spec・design（skipped）・create-plan の step のキーがアルファベット順: `- artifacts:` + インデントなしのブロックリスト、`completed_at_commit`、`id`、`skipped_reason`、`status`。id が先頭の implement の step。空のタスクの形 `tasks: {}`）で `--op start` を実行する - コミットが 1 つ、stop_reason null、期待どおりのバイト列になる（AC-1, AC-2）
- [ ] TS-2: TS-1 と同じで、ブロック形式の `tasks:` セクションと queue-state のドキュメントのスタブを使う - `queue-state.py` が動くときも start が通る（AC-1）
- [ ] TS-3: create-plan の step が `- artifacts:` から始まる routeback のフィクスチャ - create-plan の status 行が `needs_update` になり、step の中にちょうど 1 回だけ現れる（AC-3）
- [ ] TS-4: implement の step を `- base_commit: <sha>` / `  id: implement` / `  status: pending` と書く - start は sha を残し、2 つ目の `base_commit` を足さない。step を `- status: pending` / `  id: implement` と書く - start はダッシュの行を `- status: in_progress` に書き換える（AC-4）

### Integration Tests
- [ ] TS-6: 既存のスイートが変更なしで通る（AC-6）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases
- [ ] TS-5: FR3 の各形に 1 つずつサブテストを置く（直下の `id` が無い step、直下の `id` キーが 2 つある step、`id` が深くネストした位置にしかない step、`id` がブロックスカラーの本文の中にしかない step、後の行にクォート付きの `id` がある step、フローマッピングの項目） - どれも `write_failed` で止まり、何も書かれない（AC-5）

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** FR3 に挙げた形は `write_failed` で止め、何も書かない。`id` の値は現在の STEP_ITEM_RE が受け付ける形だけを受け付ける（A5）。
- **Data Protection:** `workflow.yaml` から読んだテキストを出力しない（NFR3）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| `write_failed` | FR3 に挙げた形の step があり、何も書かずに止まる | - | stdout の結果ドキュメントの stop_reason（NFR3） |
| `step not found or ambiguous` | step id が重複している（従来どおり） | - | 従来どおり |

### Error Flow

```
読めない形の step を検出 → 何も書かずに停止 → stop_reason write_failed を返す（workflow.yaml のテキストは出力しない）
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
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1 から AC-6 をすべて満たす

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし（`status: tbd` の要件は無い）

## References

- `feature-docs/workflow-step-key-order/REQUIREMENTS.md`: 要件定義書
- `em-workflow/scripts/workflow-transition.py`: 修正対象のスクリプト
- `tests/test_workflow_transition_ops.py`: 回帰テストを置くテストファイル
- `.claude/rules/core-plugin-version-bump.md`: プラグインの version の上げ方
