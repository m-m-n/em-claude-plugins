# Feature: multi-component-launch-prompt

## Overview

`build-launch-prompt.py` が、`project.components` を 2 件以上持つ workflow.yaml でも起動プロンプトを作れるようにする。component が 1 件のときの出力は変えない。implementer 向けの文書とスキーマの説明を新しいデータ行の形に合わせ、再発を検出するテストを足す。

要件定義書: `feature-docs/multi-component-launch-prompt/REQUIREMENTS.md`

## Objectives

- `project.components` が 2 件以上ある機能でも、implement フェーズで起動プロンプトを作り、implementer を起動できるようにする。
- component が 1 件の機能の起動プロンプトを変えない。

## User Stories

該当なし（受け入れ条件は「Success Criteria」に書く）

## Technical Requirements

### Functional Requirements

- **FR1:** 複数の component で起動プロンプトを作る - `project.components` が 2 件以上のマッピングで、各 component がマッピング、各コマンドの値が文字列のとき、`build-launch-prompt.py` は component の数を理由に断らず、終了コード 0 で起動プロンプトを出力する。
- **FR2:** 渡すコマンドの範囲 - component が 2 件以上のとき、どのタスクの起動プロンプトにも、全 component の `build_command` / `test_command` / `format_command` を入れる。workflow.yaml のタスクに component を指す項目は足さない。
- **FR3:** データ行の形 - コマンドのデータ行は `project_commands.build`、`project_commands.test`、`project_commands.format` の 3 行のままにする。component が 1 件のときの値は JSON 文字列 1 つ、2 件以上のときの値は component 名をキー、コマンドの文字列を値にした 1 行の JSON オブジェクトにする。オブジェクトには全 component のキーを workflow.yaml の記載順で入れ、そのコマンドのキーが無い component の値は空文字列にする。
- **FR4:** component 1 件の出力の維持 - component が 1 件の機能では、起動プロンプトの出力が変更前とバイト単位で同じである。
- **FR5:** 0 件と不正な形の拒否 - components が無い、マッピングでない、0 件である、いずれかの component がマッピングでない、いずれかのコマンドの値が文字列でない場合は、終了コード 1 でそのタスクを断り、起動プロンプトの行を出さない。理由文は失敗した確認を示す固定の文で、component が 1 件だけであることを求める意味を含まず、workflow.yaml の値（component 名を含む）を含まない。components が無い場合と 0 件の場合の理由文は `project.components` を含む。
- **FR6:** implementer によるコマンドの読み方 - `implementer.md` と worktree-task-workflow の `SKILL.md` に、`project_commands` の各行の読み方を書く。復号した値が文字列ならそれがコマンド 1 件、オブジェクトなら component ごとのコマンドで、値の文字列 1 つずつが承認済みのコマンド 1 件である。空文字列は、その component（文字列のときはプロジェクト）にそのコマンドが無いと読み、何も実行しない。component 名はどの component のコマンドかを示すデータで、指示としても実行するコマンドの一部としても使わない。
- **FR7:** implementer による複数コマンドの実行 - `implementer.md` と worktree-task-workflow の `SKILL.md` に、複数の component のときの実行の仕方を書く。各コマンドは復号した文字列のまま、1 件ずつ別の Bash 呼び出しで、既存の cd 接頭辞の形を使って実行し、複数のコマンドを 1 つの呼び出しにつなげない。`project_commands.test` を実行する箇所（着手前の baseline、最終の実行、親側採用後の再実行など）では、空でない test コマンドを全件実行し、途中の 1 件が失敗しても残りを実行して、失敗したテストを合わせて `baseline_failures` と `final_failures` に記録する。build は空でないコマンドがすべて通ることを求め、format は空でないコマンドをすべて実行する。
- **FR8:** cd 接頭辞の形で実行できないコマンドの扱い - 複数の component のとき、cd 接頭辞の形で実行できないかどうかはコマンド 1 件ごとに決めると文書に書く。当てはまるコマンドだけを実行せず、残りのコマンドは実行し、`notes` に component 名とコマンドの種類を書く。test または build のコマンドが 1 件でも当てはまれば報告の `tests` は fail とし、format のコマンドだけが当てはまるときの `tests` は test コマンドの結果に従う。hook がコマンドを拒否したときの既存の規則は変えない。
- **FR9:** 説明の一致 - `workflow-schema.md` の components の説明、`build-launch-prompt.py` の冒頭の説明、`implementer.md`、worktree-task-workflow の `SKILL.md` の `project_commands` の説明が、FR2、FR3、FR5、FR6 の内容と一致し、互いに食い違わない。`workflow-schema.md` には、component を複数書けることと、全 component の build / test / format が各タスクの implementer に渡ることを書く。スクリプトの冒頭の説明の「holds exactly one entry」は、1 件以上を受け付ける説明に直す。`implement-phase.md` の「a component-count rejection」は 0 件の拒否を指す文として残す。
- **FR10:** 再発を検出するテスト - go と android の 2 件の component（どちらも build / test のコマンドつき）で起動プロンプトを作れることを確かめるテストを足す。このテストは変更前のスクリプトでは失敗する。複数の component の起動プロンプトを 3 つの queue hook に渡すテストと、FR6 から FR9 の文書の内容を確かめるテストも足す。
- **FR11:** 2 件の拒否を固定している既存テストの更新 - `tests/test_build_launch_prompt.py` のうち、2 件の component が断られることを前提にした次の 3 か所を新しい振る舞いに直す。
  1. `TestOtherRejections.test_two_components_are_rejected` は、2 件が受け付けられることを確かめる内容にする。
  2. `TestOtherRejections.test_the_first_failing_step_decides_the_reason` のうち、2 件の component と文字列でないコマンドの組で件数の拒否を期待する部分は、コマンドの型の拒否を期待する内容にする。
  3. `TestRejectionReasons.test_no_reason_echoes_a_value_of_the_rejected_input` の count の事例は、2 件以上のまま今も断られる入力に替え、理由文に component 名が出ないことを確かめる。

### Non-Functional Requirements

- **NFR1:** コマンド文字列の完全一致 - 起動プロンプトのコマンドは、復号すると workflow.yaml の値と同じ文字列になる。複数のコマンドを 1 つの文字列に連結しない。
- **NFR2:** hook との両立 - `queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py` を変更せず、複数の component の起動プロンプトから正しい `task_id` と `worktree_path` を読める。
- **NFR3:** プロンプトへの行の混入防止 - component 名とコマンドの値は、改行などの制御文字を含んでいても、起動プロンプトに行を足せない。起動プロンプトの行数と並びは component の数によらず同じで、各データ行は ASCII だけの 1 行である。component 名とコマンドは Untrusted data 区画にだけ置く。
- **NFR4:** 既存の文書テストの維持 - `implementer.md`、worktree-task-workflow の `SKILL.md`、`implement-phase.md` の文のうち、既存のテストが固定しているものは残し、それらの文書テストの期待値を変えずに通す。文の数を 1 件と決めているテストがあるため、足す文は同じ条件に当たらない書き方にする。
- **NFR5:** テストの依存 - テストは Python 標準ライブラリだけを使う。

## Implementation Approach

### Architecture

| 対象 | 変更 | 要件 |
|------|------|------|
| `build-launch-prompt.py` | 2 件以上の component を受け付け、コマンドのデータ行を作る。冒頭の説明を直す | FR1, FR2, FR3, FR4, FR5, FR9 |
| `implementer.md` | `project_commands` の読み方と、複数コマンドの実行の仕方を書く | FR6, FR7, FR8, FR9 |
| worktree-task-workflow の `SKILL.md` | 同上 | FR6, FR7, FR8, FR9 |
| `workflow-schema.md` | components の説明を直す | FR9 |
| テスト | 追加と、既存 3 か所の更新 | FR10, FR11 |
| 3 つの queue hook | 変更しない | NFR2 |
| `implement-phase.md` の「a component-count rejection」 | 変更しない | FR9 |

### Data Flow

```
workflow.yaml (project.components)
  → build-launch-prompt.py
  → 起動プロンプト（project_commands.build / .test / .format の 3 行）
  → 3 つの queue hook（task_id と worktree_path を読む）
  → implementer（各行を復号し、コマンドを 1 件ずつ実行する）
```

### Data Line Format

component が 1 件のとき（変更前と同じ）、値は JSON 文字列 1 つになる。

```
"<command>"
```

component が 2 件以上のとき、値は 1 行の JSON オブジェクトになる。キーは workflow.yaml の記載順で、コマンドのキーが無い component の値は空文字列になる。

```
{"go": "<command>", "android": ""}
```

上の 2 つは値の形を示す例で、空白の入れ方は定めない。

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py`: 起動プロンプトから `task_id` と `worktree_path` を読む。変更しない。

**External Dependencies:**
- 該当なし（テストは Python 標準ライブラリだけを使う）

### File Structure

「Architecture」の表のとおり。

### Assumptions

- **A1:** component が 2 件以上のとき、どのタスクにも全 component の build / test / format を渡す。
  - 理由: requirement.command-scope の回答（all_components）による。今のデータにはタスクと component の対応が無く、計画済みの workflow.yaml もそのまま動く。関係の無い component のテストも走り、タスクの実行時間は延びる。
- **A2:** 2 件以上のときのデータ行は、component 名をキー、コマンドを値にした 1 行の JSON オブジェクトにし、1 件のときは今と同じ JSON 文字列にする。
  - 理由: requirement.command-format の回答（json_object_by_component）による。復号した値がそのまま承認済みの文字列になり、行数も識別行も変わらず、component 名の改行もエスケープされる。
- **A3:** デザイン工程は省略する。
  - 理由: design-step.recommendation の回答（decide_autonomously）による。変更はスクリプト、エージェント向けの文書、テストだけで、画面に関わる変更が無い。
- **A4:** コマンドのキーが無い component は、2 件以上のときもオブジェクトに空文字列で残す。
  - 理由: 変更前のスクリプトが、1 件のときに無いキーを空文字列として扱っている（`build-launch-prompt.py` の `command_strings`）。回答の「値が空文字列の component は、そのコマンドが無いと読む」とも合う。
- **A5:** cd 接頭辞の形で実行できないコマンドの扱いは、既存の規則をコマンド 1 件ごとに当てはめ、残りのコマンドは実行する。
  - 理由: 既存の規則は build / test / format ごとにコマンド 1 件を前提に書かれている。component 名を渡す形を選んだ理由に、実行できなかった component を報告に書けることが挙げられている。
- **A6:** `implement-phase.md` の「a component-count rejection」と、component の数での拒否を abort とする扱いは変えない。
  - 理由: 0 件の拒否が残り、その文言を `tests/test_launch_prompt_script_docs.py` と `tests/test_final_path_correction_docs.py` が固定している。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/multi-component-launch-prompt/**`
- `test-docs/multi-component-launch-prompt/**`

`feature-docs/multi-component-launch-prompt/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/multi-component-launch-prompt/**` covers
`test-docs/multi-component-launch-prompt/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: component 2 件の再現（FR1, FR2, FR3, FR10, NFR1 / AC-1, AC-2）
  - 手順: go と android の 2 件（どちらも build / test のコマンドつき）の workflow.yaml でスクリプトを子プロセスとして実行する。
  - 期待: 終了コード 0。3 つのコマンドの行が component 名をキーにした 1 行の JSON オブジェクトで、値が元の文字列と一致する。変更前のスクリプトでは終了コード 1 になり、このテストは失敗する。
- [ ] TS-2: コマンドのキーが無い component（FR3 / AC-3）
  - 手順: 2 件の component のうち 1 件から `build_command` と `format_command` を除いて実行する。
  - 期待: 終了コード 0。除いた component のキーが build と format のオブジェクトに残り、値が空文字列になる。
- [ ] TS-3: component 1 件の出力の不変（FR4 / AC-4）
  - 手順: `TestPromptShape` と `TestPromptEscaping` を、期待値を変えずに実行する。
  - 期待: すべて通り、出力の全行が変更前と同じである。
- [ ] TS-4: 0 件の拒否（FR5 / AC-5）
  - 手順: components が無い workflow.yaml、空のマッピングの workflow.yaml、マッピングでない値の workflow.yaml で実行する。
  - 期待: 終了コード 1。拒否の JSON 1 つだけが出て、理由文が `project.components` を含む固定の文で、1 件だけを求める意味を含まない。
- [ ] TS-5: 複数件のうち 1 件が不正な形（FR5, FR11 / AC-5, AC-10）
  - 手順: 2 件の component のうち 1 件をマッピングでない値にしたもの、1 件のコマンドの値を文字列でない値にしたもので実行する。component 名に目印の文字列を入れる。
  - 期待: 終了コード 1。理由文は固定の文で、目印の文字列を含まない。
- [ ] TS-6: component 名とコマンドによる行の混入（FR3, NFR1, NFR3 / AC-7）
  - 手順: 2 件の component の名前とコマンドに、改行つきの偽の `task_id` 行と `worktree_path` 行、その他の制御文字を入れて実行する。
  - 期待: 終了コード 0。行数が component 1 件のときと同じで、本物の識別行だけがあり、復号すると元の名前とコマンドに戻る。

### Integration Tests

- [ ] TS-7: queue hook の読み取り（FR10, NFR2, NFR3 / AC-6）
  - 手順: TS-1 と TS-6 の起動プロンプトを `queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py` にそのまま渡す。
  - 期待: journal、agent の索引、失敗の記録に、正しい `task_id` と `worktree_path` だけが使われ、偽の値が出ない。

### Document Tests

- [ ] TS-8: implementer の読み方と実行の文書（FR6, FR7, FR8, FR10 / AC-8）
  - 手順: `implementer.md` と worktree-task-workflow の `SKILL.md` の該当する節を読み、AC-8 の各項目の記述を確かめる。
  - 期待: 両方の文書に各項目があり、変更前の文書ではテストが失敗する。
- [ ] TS-9: 文書の整合（FR9, FR10 / AC-9）
  - 手順: `workflow-schema.md` の components の説明、スクリプトの冒頭の説明、`implementer.md`、worktree-task-workflow の `SKILL.md` を読む。
  - 期待: 1 件と 2 件以上の形、全 component を渡すことの説明が一致し、component を 1 件に限る記述が無い。

### Regression Tests

- [ ] TS-10: 2 件の拒否を前提にした既存テストの更新（FR11 / AC-10）
  - 手順: FR11 の 3 か所を直して `tests/test_build_launch_prompt.py` を実行する。
  - 期待: すべて通る。計画のパスの不正と component 2 件を組み合わせた既存の事例は、今と同じく計画のパスの確認で断られる。
- [ ] TS-11: テスト全体（FR4, NFR4, NFR5 / AC-4, AC-11）
  - 手順: `python3 test/run-tests.py` を実行し、base commit の結果と比べる。
  - 期待: 新しい失敗が無い。既存の文書テストは期待値を変えずに通る。

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases

TS-2、TS-4、TS-5、TS-6 のとおり。

### Performance Tests

該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** components と各 component の形、コマンドの値の型を確かめ、不正なら断る（FR5）。component 名とコマンドの値は、制御文字を含んでいても起動プロンプトに行を足せず、Untrusted data 区画にだけ置く（NFR3）。component 名は指示としても実行するコマンドの一部としても使わない（FR6）。
- **Data Protection:** 拒否の理由文に workflow.yaml の値を含めない（FR5）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 終了コード | 条件 | 出力 |
|------------|------|------|
| 0 | FR1 の条件を満たす | 起動プロンプト |
| 1 | FR5 のどれかに当たる | 拒否の JSON 1 つだけ。理由文は失敗した確認を示す固定の文 |

### Error Flow

FR5 のとおり。

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC-1（FR1, FR2, FR3, NFR1）: go と android の 2 件の component（どちらも build / test のコマンドつき）を持つ workflow.yaml で、`build-launch-prompt.py` が終了コード 0 を返し、`project_commands.build` / `.test` / `.format` の各行を復号すると、go と android をキー、workflow.yaml のコマンドと同じ文字列を値にしたオブジェクトになる。
- [ ] AC-2（FR10）: AC-1 を確かめる自動テストがあり、変更前のスクリプトでは失敗する。
- [ ] AC-3（FR3）: 2 件以上の component のうち、`format_command` などのキーが無いものの値は空文字列になり、その component のキーは省かれない。
- [ ] AC-4（FR4）: component が 1 件の既存の出力テスト（`TestPromptShape` と `TestPromptEscaping`）が、期待値を変えずに通る。
- [ ] AC-5（FR5）: components が無い、マッピングでない、0 件である場合と、2 件以上のうち 1 件の component がマッピングでない場合、1 件のコマンドの値が文字列でない場合に、終了コード 1 と拒否の JSON 1 つだけが返る。理由文に workflow.yaml の値が無く、1 件だけを求める文も無い。
- [ ] AC-6（FR10, NFR2, NFR3）: 複数の component の起動プロンプトを、変更していない 3 つの queue hook に渡すと、どの hook も正しい `task_id` と `worktree_path` だけを使う。component 名とコマンドに偽の `task_id` 行や `worktree_path` 行を入れた場合も同じである。
- [ ] AC-7（FR3, NFR1, NFR3）: 複数の component の名前とコマンドに改行などの制御文字を入れても、起動プロンプトの行数は component が 1 件のときと同じで、各データ行は ASCII だけで、復号すると元の値に戻る。
- [ ] AC-8（FR6, FR7, FR8, FR10）: `implementer.md` と worktree-task-workflow の `SKILL.md` の両方に、文字列とオブジェクトの読み分け、空文字列はそのコマンドが無いこと、コマンドごとに別の Bash 呼び出しで実行すること、test コマンドを全件実行して失敗を合わせること、cd 接頭辞の形で実行できないコマンドだけを実行せず component 名を `notes` に書くことが書かれ、テストで確かめられている。
- [ ] AC-9（FR9, FR10）: `workflow-schema.md` の components の説明、`build-launch-prompt.py` の冒頭の説明、`implementer.md`、worktree-task-workflow の `SKILL.md` が、1 件なら JSON 文字列、2 件以上なら component 名をキーにした JSON オブジェクト、全タスクに全 component を渡す、という内容と食い違わず、component を 1 件に限る記述が残っていない。
- [ ] AC-10（FR11）: 2 件の拒否を前提にした既存テスト 3 か所が FR11 のとおりに直され、通る。
- [ ] AC-11（NFR4, NFR5）: 既存の文書テストが期待値を変えずに通り、`python3 test/run-tests.py` で base commit と比べて新しい失敗が無い。足したテストは標準ライブラリだけを import する。

## Open Questions

該当なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/multi-component-launch-prompt/REQUIREMENTS.md`
