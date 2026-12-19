# Feature: same-run-failed-stop-mapping

## Overview

`em-workflow/references/batch-terminal-line.md` の `## Stop point coverage` の 'Precedence rule:' の段落で、`stop-condition-3` の行の結び付きを制限する文（'Correspondingly, the `stop-condition-3` row's meaning binds a stop at Step B's entry evaluation ...' で始まる文）をその場で書き換える。書き換え後は、Step B の入口の評価で、今回の走行が `implement` 以外の step の通常の失敗として書いた `failed` / `needs_update` を読む停止も、`stop-condition-3` / `step_needs_intervention` に結び付く。ただし、その状態が固有の行を持つ経路で書かれたものでない場合に限る。`tests/test_batch_stop_contract.py` に回帰テストを足し、`tests/test_final_path_correction_docs.py` の段落のバイト固定を新しい段落に合わせる。

このティアでは REQUIREMENTS.md を作らない。この SPEC.md が唯一の仕様文書になる。

## Objectives

- Step B の入口の評価で止まる batch 走行のうち、今回の走行が `implement` 以外の step の通常の失敗として書いた `failed` / `needs_update` を読む停止は、`unmapped_stop` ではなく `stop-condition-3` / `step_needs_intervention` に結び付く。ただし、その状態が固有の行を持つ経路で書かれたものでない場合に限る。例: 今回の走行の review の `failed`、rework の上限に達していない verify の `failed`。
- `tests/test_batch_stop_contract.py` のテストが、今回の走行の review の `failed` と、以前の走行が残した `failed` の両方について、この結び付きの後退を検出する。

## User Stories

### US1: 今回の走行が書いた failed の停止が 1 つの行に結び付く
batch 構造化結果の読み手として、今回の走行が `implement` 以外の step の通常の失敗として書いた `failed` / `needs_update` を読む停止を、契約から 1 つの行に結び付けたい。

**Acceptance Criteria:**
- [ ] AC1: batch-terminal-line.md で、今回の走行の review の `failed`、または rework の上限に達していない今回の走行の verify の `failed` を読む停止は、ちょうど 1 つの行 `stop-condition-3` / `step_needs_intervention` に結び付く。Fallback rule（`unmapped_stop`）はもう適用されない。（FR1、FR3）
- [ ] AC2: 以前の走行が残した `failed` / `needs_update` を読む停止は引き続き `stop-condition-3` に結び付く。`implement` の `failed_kind` と自動再開の回数の上限による制限も引き続き書かれている。（FR1）
- [ ] AC3: 新しい今回の走行の節は `implement` 以外の step にだけ適用される。Control-character / Plan-path / Same-cause の文言は base とバイト単位で同一である。（FR2）

### US2: 結び付きの後退をテストで検出する
契約の保守者として、この結び付きが後退したときにテストで検出したい。

**Acceptance Criteria:**
- [ ] AC4: `tests/test_batch_stop_contract.py` の新しい照合が、現在の文書に対して通り、変更前の段落をそのまま持つ定数に対して失敗する。空振りでないことの確認も通る。（FR4）
- [ ] AC5: `tests/test_final_path_correction_docs.py` の `PP_PRECEDENCE_PARAGRAPH` が現在の段落と等しい。`test_abort_terminal_commit_precedence.py`、`test_control_char_abort_stop_reason.py`、`test_orphaned_infra_resume_batch_docs.py`、`test_no_work_required_stop.py`、`test_stop_reason_catch_all.py` は変更なしで通る。（FR5、NFR2）

### 全体

**Acceptance Criteria:**
- [ ] AC6: coverage の表は 14 行、コードの集合は 13 個、`step_needs_intervention` の行は変わらず、`python3 -m unittest discover -s tests` が 0 で終わる。（NFR1、NFR3）

## Technical Requirements

### Functional Requirements
- **FR1:** stop-condition-3 の制限の文を書き換える。`em-workflow/references/batch-terminal-line.md` の 'Precedence rule:' の段落で、'Correspondingly, the `stop-condition-3` row's meaning binds a stop at Step B's entry evaluation ...' で始まる文を書き換える。書き換え後、`stop-condition-3` の行は、Step B の入口の評価で次のどちらかの `failed` / `needs_update` の状態を読む停止に結び付く。
    - (a) 今回の走行のどの経路も生成していない状態。例: 以前の走行の `implement-second-failure` が残した `failed`。
    - (b) `implement` 以外の step（create-spec、design、create-plan、review、verify、retrospect）について、今回の走行がその step の通常の失敗として書いた状態。ただし、固有の行を持つ経路で書かれたものでない場合に限る。例: `review` の `failed`、rework の上限に達していない `verify` の `failed`。

  `implement` の step の `failed` については、既存の制限（`failed_kind` が `decision`、または自動再開の試行回数が上限に達している）をこの文に残す。
- **FR2:** implement の step の今回の走行の書き込みは変えない。`implement` の step の今回の走行の書き込みは、引き続き既存の文言が扱う。対象は `implement-second-failure` とその自動再開の補足、Same-cause write rejection の結び付き、Control-character と Plan-path の名前付きの例外。Control-character と Plan-path の段落は文言を保つ（'named exception to the `stop-condition-3` row's current-run exclusion'、'it is not a general rule for other current-run routes that write `implement: failed` / `failed_kind: decision`'）。今回の走行の除外は implement の step には引き続き適用されるので、この文言は正確なままである。
- **FR3:** 固有の行の優先を保つ。今回の走行がその phase 自身の中断の経路で停止に達した場合、`implement-second-failure`、`verify-rework-cap`、`docs-commit-conflict` は `stop-condition-3` より優先される。ゲートの中断で達した停止はそのゲートの行を保つ。FR1 の (b) は、固有の行を持つ経路以外で書かれた状態だけを扱う。
- **FR4:** test_batch_stop_contract.py の回帰テスト。`tests/test_batch_stop_contract.py` に、`## Stop point coverage` の節の 'Precedence rule:' の段落を対象とする照合を足す。照合は次の 2 点を確かめる。
    - 段落が、今回の走行の review の `failed` の停止（固有の行を持つ経路以外で書かれた、`implement` 以外の step の通常の失敗）を `stop-condition-3` の行に結び付けている。
    - 段落が、以前の走行が残した `failed` を引き続き `stop-condition-3` に結び付けている。

  照合には、base のリビジョンの変更前の段落をそのまま持つ新しい定数に対する否定の確認を付ける。このモジュールには古い内容の `PRE_CHANGE_PRECEDENCE_PARAGRAPH` がすでにあるので、新しい定数は別の名前にする。空振りでないことの確認で、定数が実際の段落であることを確かめる。定数は 'Precedence rule:' で始まり、以前の走行の節を持ち、今回の走行の節を持たない。モジュールの docstring にこの追加を記録する。
- **FR5:** Precedence の段落のバイト固定を合わせる。`tests/test_final_path_correction_docs.py` の `PP_PRECEDENCE_PARAGRAPH` を、その場で書き換え後の段落のバイト列に更新する。コメントを延ばし、orphaned-infra-resume/task0004 と同じようにこのフィーチャーの編集を記録する。NFR2 の目印を保てば、他の既存の固定は変わらない。

### Non-Functional Requirements
- **NFR1 - 節の他の部分:** coverage の表は 14 行を保ち、理由コードの集合は 13 個を保ち、`step_needs_intervention` の Meaning の行はバイト単位で同一に保つ。`## Stop point coverage` の節の他の段落は変えず、Precedence → Plan-path → Same-cause の段落の順序を保つ。
- **NFR2 - 既存の目印:** 書き換えた 'Precedence rule:' の段落は、既存のテストが現在の文書に対して確かめる目印をすべて保つ。そのため、更新が要るのは FR5 のバイト固定だけである。
    - (1) 連続した句 "binds a stop at Step B's entry evaluation that reads a `failed` / `needs_update` status no route of the current run produced" が、'named exception to the `stop-condition-3` row's current-run exclusion' より前にある（`test_control_char_abort_stop_reason.py` の `EXCLUSION_ANCHOR`）。
    - (2) 次の句がすべて残る: 'phase-specific stop point takes precedence over the generic'、"through that phase's own abort route"、'no route of the current run produced'、"write a step's status"、'aborts without writing any status'、'the failed status write is itself its stop cause'、'`failed_kind` reads `decision`'、'`implement-second-failure`'、'`verify-rework-cap`'、'`docs-commit-conflict`'、'`stop-condition-3`'、'`failed`'、'`needs_update`'。
    - (3) 生の節 'or where the automatic-resume attempt count has reached\nits cap per `skills/develop/SKILL.md` (see the `step_needs_intervention`\nrow above).' が行の折り返しを保つ。
    - (4) 自動再開の補足の文の直後が引き続き 'Correspondingly,' である。
    - (5) 段落は空行を持たず、バイト単位で同一の Control-character の例外の文で終わる。`no-work-required` を名指ししない。何も `unmapped_stop` に肯定的に結び付けない。'no phase-specific row covers' と "all three leave a step's status `failed`" を含まない。
- **NFR3 - テスト:** `python3 -m unittest discover -s tests` が 0 で終わる。
- **NFR4 - version:** プラグインの version は変更しない。push 時に GitHub Actions が patch を上げる。
- **NFR5 - 変更しないファイル:** `feature-docs/stop-reason-coverage/SPEC.md` と `em-workflow/skills/develop/SKILL.md` は変更しない。

## Implementation Approach

### Architecture

**System Architecture:**
該当なし（契約文書とテストの変更）

**Component Diagram:**
```
em-workflow/references/batch-terminal-line.md
  └── ## Stop point coverage
        ├── coverage の表（14 行、変えない、NFR1）
        ├── 'Precedence rule:' の段落
        │     └── 'Correspondingly, ...' で始まる stop-condition-3 の制限の文（書き換える、FR1）
        │           ├── (a) 今回の走行のどの経路も生成していない状態
        │           ├── (b) implement 以外の step の今回の走行の通常の失敗
        │           └── implement の failed_kind / 自動再開の上限の制限（保つ）
        ├── Plan-path の段落（変えない、FR2）
        └── Same-cause の段落（変えない、FR2）

tests/
  ├── test_batch_stop_contract.py ── 新しい照合・変更前の段落の定数・空振りでないことの確認（FR4）
  └── test_final_path_correction_docs.py ── PP_PRECEDENCE_PARAGRAPH のバイト固定を更新（FR5）
```

### Data Flow

```
Step B の入口の評価で failed / needs_update を読む停止
  → 今回の走行がその phase 自身の中断の経路で達した
      → implement-second-failure / verify-rework-cap / docs-commit-conflict の行（FR3）
  → ゲートの中断で達した
      → そのゲートの行（FR3）
  → 今回の走行のどの経路も生成していない状態（以前の走行が残した failed など）
      → stop-condition-3 / step_needs_intervention（FR1 (a)）
  → implement 以外の step の、今回の走行の通常の失敗（固有の行を持つ経路以外）
      → stop-condition-3 / step_needs_intervention（FR1 (b)）
  → implement の step の今回の走行の書き込み
      → 既存の文言のまま（failed_kind / 自動再開の上限の制限、implement-second-failure、
        Same-cause、Control-character、Plan-path、FR2）
```

### 前提

- A1（中、取り消し可）: 別の段落を足すのではなく、stop-condition-3 の制限の文をその場で書き換える。根拠: requirement.fix-approach への回答 rewrite_sentence（batch の Codex への相談）。
- A2（中、取り消し可）: 修正後の今回の走行の結び付きは create-spec、design、create-plan、review、verify、retrospect を対象とする。implement の step の今回の走行の書き込みは既存の文言のまま扱う。根拠: requirement.implement-step-scope への回答 exclude_implement。
- A3（低）: `feature-docs/stop-reason-coverage/SPEC.md` は変更しない。根拠: 回答 no_amend。
- A4（低）: 書き換えは既存の目印の句を保ち（NFR2）、文の中での追加になるので、更新が要る固定のテストは `test_final_path_correction_docs.py` のバイト固定だけである。
- A5（低）: `skills/develop/SKILL.md` は変更不要。その stop-condition-3 の記述はすでに期待する結び付きを書いている。
- A6（低）: プラグインの version は触らない（`.claude/rules/core-plugin-version-bump.md`）。

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/batch-terminal-line.md`: `## Stop point coverage` の 'Precedence rule:' の段落（FR1）。
- `tests/test_batch_stop_contract.py`: 既存の `PRE_CHANGE_PRECEDENCE_PARAGRAPH` と名前が重ならない新しい定数（FR4）。
- `tests/test_final_path_correction_docs.py`: `PP_PRECEDENCE_PARAGRAPH`（FR5）。
- `tests/test_control_char_abort_stop_reason.py`、`tests/test_abort_terminal_commit_precedence.py`、`tests/test_orphaned_infra_resume_batch_docs.py`、`tests/test_no_work_required_stop.py`、`tests/test_stop_reason_catch_all.py`: 目印を確かめる既存のテスト。変更しない（NFR2、AC5）。

**External Dependencies:**
- Python 標準ライブラリ unittest（NFR3）

### File Structure

変更するもの:
```
em-workflow/references/batch-terminal-line.md   # 'Precedence rule:' の段落の stop-condition-3 の制限の文
tests/test_batch_stop_contract.py               # 新しい照合・変更前の段落の定数・docstring
tests/test_final_path_correction_docs.py        # PP_PRECEDENCE_PARAGRAPH とそのコメント
```

変更しないもの: `feature-docs/stop-reason-coverage/SPEC.md`、`em-workflow/skills/develop/SKILL.md`、プラグインの version。

## Declared Change Set

フィーチャー固有のパスは手で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/same-run-failed-stop-mapping/**`
- `test-docs/same-run-failed-stop-mapping/**`

`feature-docs/same-run-failed-stop-mapping/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` で、この節は引用のみでルールは再掲しない。

`test-docs/same-run-failed-stop-mapping/**` に含まれるもの: タスクごとのテスト記録 `test-docs/same-run-failed-stop-mapping/{T}.tests.yaml`。生成主体は `implement-phase.md` で、この節は引用のみでルールは再掲しない。

この 2 つのデフォルトの項目は、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載がないことを除外とはみなさない。除外は意図的で明示的な絞り込みとする。

この宣言はスーパーセットの主張で、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要があり、等しい必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/same-run-failed-stop-mapping/` ディレクトリを生成しないが、宣言した `test-docs/same-run-failed-stop-mapping/**` はその場合も正しい。生成されないパスを宣言していても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: 今回の走行の review の failed（AC1、AC4） - 照合が、現在の 'Precedence rule:' の段落の中に、今回の走行が書いた `implement` 以外の step の通常の失敗の状態（固有の行を持つ経路以外で書かれたもの）を `stop-condition-3` に結び付ける節を見つける。その節は `review` の `failed` を名指ししている。
- [ ] TS-2: 以前の走行が残したもの（AC2、AC4） - 照合が、今回の走行のどの経路も生成していない状態（以前の走行が残した `failed`）を `stop-condition-3` に結び付ける節を見つける。

### Integration Tests
該当なし

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-3: 否定の確認（AC4） - 変更前の段落をそのまま持つ定数に対して、照合が AssertionError を出す。TS-2 の半分は通り、TS-1 の半分が失敗する。
- [ ] TS-4: 空振りでないことの確認（AC4） - 変更前の段落の定数が 'Precedence rule:' で始まり、'no route of the current run produced' と "a `failed` left by an earlier run's" を含み、今回の走行の節を含まない。

### 回帰
- [ ] TS-5: implement の除外と Control-character の末尾（AC3） - 今回の走行の節が `implement` の除外を名指ししている。Control-character の末尾が base とバイト単位で同一である（`test_orphaned_infra_resume_batch_docs.py` の既存の確認）。
- [ ] TS-6: スイート全体（AC5、AC6） - 更新した `PP_PRECEDENCE_PARAGRAPH` のバイト固定と、変更していない目印と表の固定を含め、スイート全体が通る。

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 該当なし
- **Data Protection:** 該当なし
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 失敗 | 条件 | 対応 |
|------|------|------|
| 今回の走行の節がない | 'Precedence rule:' の段落が、今回の走行の review の `failed` を `stop-condition-3` に結び付けていない | FR4 の照合が失敗する |
| 以前の走行の節がない | 段落が、以前の走行が残した `failed` を `stop-condition-3` に結び付けていない | FR4 の照合が失敗する |
| バイト固定の食い違い | `PP_PRECEDENCE_PARAGRAPH` が現在の段落と異なる | `test_final_path_correction_docs.py` が失敗する |
| 目印の欠落 | NFR2 の目印のどれかが段落から消えた | 既存の目印のテストが失敗する |

### Error Flow

```
テストが batch-terminal-line.md の 'Precedence rule:' の段落を読む
  → 節・目印・バイト列のどれかが欠ける、または食い違う → テストが失敗する
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC1 から AC6 を満たす
- [ ] すべての機能要件を実装し、テストしている
- [ ] すべてのテストシナリオが通る

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Implementation Phases (if applicable)

該当なし

## References

- `em-workflow/references/batch-terminal-line.md`: `## Stop point coverage` の 'Precedence rule:' の段落
- `tests/test_batch_stop_contract.py`
- `tests/test_final_path_correction_docs.py`: `PP_PRECEDENCE_PARAGRAPH`
- `tests/test_control_char_abort_stop_reason.py`: `EXCLUSION_ANCHOR`
