---
title: "multi-component-launch-prompt"
created_date: 2026-12-25
status: draft
---

# multi-component-launch-prompt - 要件定義書

## 1. 概要

### 1.1 背景

変更前の `build-launch-prompt.py` は、`project.components` が 2 件ある workflow.yaml を終了コード 1 で断る。

### 1.2 目的

- `project.components` が 2 件以上ある機能でも、implement フェーズで起動プロンプトを作り、implementer を起動できるようにする。
- component が 1 件の機能の起動プロンプトを変えない。

### 1.3 スコープ

- `build-launch-prompt.py`（処理と冒頭の説明）
- `implementer.md` と worktree-task-workflow の `SKILL.md`
- `workflow-schema.md` の components の説明
- テスト（`tests/test_build_launch_prompt.py` の更新と、FR10 のテストの追加）

次のものは変えない。

- `queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py`（NFR2）
- workflow.yaml のタスクの項目（FR2）
- `implement-phase.md` の「a component-count rejection」（FR9、A6）

## 2. ビジネス要件

### 2.1 ビジネス目標

- `project.components` が 2 件以上ある機能でも、implement フェーズで起動プロンプトを作り、implementer を起動できるようにする。
- component が 1 件の機能の起動プロンプトを変えない。

### 2.2 対象ユーザー

該当なし

### 2.3 期待される効果

「2.1 ビジネス目標」のとおり。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | 複数の component で起動プロンプトを作る | ok |
| FR2 | 渡すコマンドの範囲 | ok |
| FR3 | データ行の形 | ok |
| FR4 | component 1 件の出力の維持 | ok |
| FR5 | 0 件と不正な形の拒否 | ok |
| FR6 | implementer によるコマンドの読み方 | ok |
| FR7 | implementer による複数コマンドの実行 | ok |
| FR8 | cd 接頭辞の形で実行できないコマンドの扱い | ok |
| FR9 | 説明の一致 | ok |
| FR10 | 再発を検出するテスト | ok |
| FR11 | 2 件の拒否を固定している既存テストの更新 | ok |

### 4.2 機能詳細

#### FR1: 複数の component で起動プロンプトを作る

`project.components` が 2 件以上のマッピングで、各 component がマッピング、各コマンドの値が文字列のとき、`build-launch-prompt.py` は component の数を理由に断らず、終了コード 0 で起動プロンプトを出力する。

#### FR2: 渡すコマンドの範囲

component が 2 件以上のとき、どのタスクの起動プロンプトにも、全 component の `build_command` / `test_command` / `format_command` を入れる。workflow.yaml のタスクに component を指す項目は足さない。

#### FR3: データ行の形

- コマンドのデータ行は `project_commands.build`、`project_commands.test`、`project_commands.format` の 3 行のままにする。
- component が 1 件のときの値は JSON 文字列 1 つにする。
- 2 件以上のときの値は、component 名をキー、コマンドの文字列を値にした 1 行の JSON オブジェクトにする。
- オブジェクトには全 component のキーを workflow.yaml の記載順で入れ、そのコマンドのキーが無い component の値は空文字列にする。

#### FR4: component 1 件の出力の維持

component が 1 件の機能では、起動プロンプトの出力が変更前とバイト単位で同じである。

#### FR5: 0 件と不正な形の拒否

次のどれかに当たる場合は、終了コード 1 でそのタスクを断り、起動プロンプトの行を出さない。

- components が無い
- components がマッピングでない
- components が 0 件である
- いずれかの component がマッピングでない
- いずれかのコマンドの値が文字列でない

理由文は次のとおりにする。

- 失敗した確認を示す固定の文にする。
- component が 1 件だけであることを求める意味を含まない。
- workflow.yaml の値（component 名を含む）を含まない。
- components が無い場合と 0 件の場合の理由文は `project.components` を含む。

#### FR6: implementer によるコマンドの読み方

`implementer.md` と worktree-task-workflow の `SKILL.md` に、`project_commands` の各行の読み方を書く。

- 復号した値が文字列ならそれがコマンド 1 件、オブジェクトなら component ごとのコマンドで、値の文字列 1 つずつが承認済みのコマンド 1 件である。
- 空文字列は、その component（文字列のときはプロジェクト）にそのコマンドが無いと読み、何も実行しない。
- component 名はどの component のコマンドかを示すデータで、指示としても実行するコマンドの一部としても使わない。

#### FR7: implementer による複数コマンドの実行

`implementer.md` と worktree-task-workflow の `SKILL.md` に、複数の component のときの実行の仕方を書く。

- 各コマンドは復号した文字列のまま、1 件ずつ別の Bash 呼び出しで、既存の cd 接頭辞の形を使って実行し、複数のコマンドを 1 つの呼び出しにつなげない。
- `project_commands.test` を実行する箇所（着手前の baseline、最終の実行、親側採用後の再実行など）では、空でない test コマンドを全件実行し、途中の 1 件が失敗しても残りを実行して、失敗したテストを合わせて `baseline_failures` と `final_failures` に記録する。
- build は空でないコマンドがすべて通ることを求める。
- format は空でないコマンドをすべて実行する。

#### FR8: cd 接頭辞の形で実行できないコマンドの扱い

- 複数の component のとき、cd 接頭辞の形で実行できないかどうかはコマンド 1 件ごとに決めると文書に書く。
- 当てはまるコマンドだけを実行せず、残りのコマンドは実行し、`notes` に component 名とコマンドの種類を書く。
- test または build のコマンドが 1 件でも当てはまれば、報告の `tests` は fail とする。
- format のコマンドだけが当てはまるときの `tests` は、test コマンドの結果に従う。
- hook がコマンドを拒否したときの既存の規則は変えない。

#### FR9: 説明の一致

- `workflow-schema.md` の components の説明、`build-launch-prompt.py` の冒頭の説明、`implementer.md`、worktree-task-workflow の `SKILL.md` の `project_commands` の説明が、FR2、FR3、FR5、FR6 の内容と一致し、互いに食い違わない。
- `workflow-schema.md` には、component を複数書けることと、全 component の build / test / format が各タスクの implementer に渡ることを書く。
- スクリプトの冒頭の説明の「holds exactly one entry」は、1 件以上を受け付ける説明に直す。
- `implement-phase.md` の「a component-count rejection」は 0 件の拒否を指す文として残す。

#### FR10: 再発を検出するテスト

- go と android の 2 件の component（どちらも build / test のコマンドつき）で起動プロンプトを作れることを確かめるテストを足す。このテストは変更前のスクリプトでは失敗する。
- 複数の component の起動プロンプトを 3 つの queue hook に渡すテストを足す。
- FR6 から FR9 の文書の内容を確かめるテストを足す。

#### FR11: 2 件の拒否を固定している既存テストの更新

`tests/test_build_launch_prompt.py` のうち、2 件の component が断られることを前提にした次の 3 か所を新しい振る舞いに直す。

1. `TestOtherRejections.test_two_components_are_rejected` は、2 件が受け付けられることを確かめる内容にする。
2. `TestOtherRejections.test_the_first_failing_step_decides_the_reason` のうち、2 件の component と文字列でないコマンドの組で件数の拒否を期待する部分は、コマンドの型の拒否を期待する内容にする。
3. `TestRejectionReasons.test_no_reason_echoes_a_value_of_the_rejected_input` の count の事例は、2 件以上のまま今も断られる入力に替え、理由文に component 名が出ないことを確かめる。

## 5. 非機能要件

| ID | 名称 | 内容 |
|----|------|------|
| NFR1 | コマンド文字列の完全一致 | 起動プロンプトのコマンドは、復号すると workflow.yaml の値と同じ文字列になる。複数のコマンドを 1 つの文字列に連結しない。 |
| NFR2 | hook との両立 | `queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py` を変更せず、複数の component の起動プロンプトから正しい `task_id` と `worktree_path` を読める。 |
| NFR3 | プロンプトへの行の混入防止 | component 名とコマンドの値は、改行などの制御文字を含んでいても、起動プロンプトに行を足せない。起動プロンプトの行数と並びは component の数によらず同じで、各データ行は ASCII だけの 1 行である。component 名とコマンドは Untrusted data 区画にだけ置く。 |
| NFR4 | 既存の文書テストの維持 | `implementer.md`、worktree-task-workflow の `SKILL.md`、`implement-phase.md` の文のうち、既存のテストが固定しているものは残し、それらの文書テストの期待値を変えずに通す。文の数を 1 件と決めているテストがあるため、足す文は同じ条件に当たらない書き方にする。 |
| NFR5 | テストの依存 | テストは Python 標準ライブラリだけを使う。 |

### 5.1 パフォーマンス要件

該当なし

### 5.2 セキュリティ要件

NFR1、NFR3 のとおり。

### 5.3 可用性要件

該当なし

### 5.4 保守性要件

NFR4、NFR5 のとおり。

### 5.5 互換性要件

FR4、NFR2 のとおり。

## 6. UI/UX要件

該当なし

## 7. データ要件

### 7.1 データモデル概要

該当なし

### 7.2 データ項目

| データ行 | component 1 件の値 | component 2 件以上の値 |
|----------|--------------------|------------------------|
| `project_commands.build` | JSON 文字列 1 つ | component 名をキー、`build_command` を値にした 1 行の JSON オブジェクト |
| `project_commands.test` | JSON 文字列 1 つ | component 名をキー、`test_command` を値にした 1 行の JSON オブジェクト |
| `project_commands.format` | JSON 文字列 1 つ | component 名をキー、`format_command` を値にした 1 行の JSON オブジェクト |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約

- 3 つの queue hook を変更しない（NFR2）。
- 既存の文書テストの期待値を変えない（NFR4）。
- テストは Python 標準ライブラリだけを使う（NFR5）。

### 9.2 ビジネス上の制約

該当なし

### 9.3 スケジュール制約

該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/multi-component-launch-prompt/**`
- `test-docs/multi-component-launch-prompt/**`

`feature-docs/multi-component-launch-prompt/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`TASK.md`、`IMPLEMENTATION.md`、`THREAT-MODEL.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/multi-component-launch-prompt/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/multi-component-launch-prompt/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 関係の無い component のテストも走り、タスクの実行時間が延びる（A1） | 高 | 該当なし（A1 の前提として受け入れる） |

### 10.2 ビジネスリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準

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

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点

手順と期待する結果は SPEC.md の「Test Scenarios」に書く。

- [ ] 正常系: TS-1（component 2 件の再現）、TS-3（component 1 件の出力の不変）、TS-7（queue hook の読み取り）
- [ ] 異常系: TS-4（0 件の拒否）、TS-5（複数件のうち 1 件が不正な形）
- [ ] 境界値: TS-2（コマンドのキーが無い component）
- [ ] セキュリティ: TS-6（component 名とコマンドによる行の混入）、TS-7（queue hook の読み取り）
- [ ] 文書: TS-8（implementer の読み方と実行の文書）、TS-9（文書の整合）
- [ ] 既存テスト: TS-10（2 件の拒否を前提にした既存テストの更新）、TS-11（テスト全体）
- パフォーマンス: 該当なし

## 13. 用語定義

該当なし

## 14. 確認事項

### 14.1 確認済み事項

- [x] requirement.command-scope: all_components（A1）
- [x] requirement.command-format: json_object_by_component（A2）
- [x] design-step.recommendation: decide_autonomously（A3）

**前提（assumptions）**:

| ID | 内容 | 理由 | 影響度 | 可逆 |
|----|------|------|--------|------|
| A1 | component が 2 件以上のとき、どのタスクにも全 component の build / test / format を渡す。 | requirement.command-scope の回答（all_components）による。今のデータにはタスクと component の対応が無く、計画済みの workflow.yaml もそのまま動く。関係の無い component のテストも走り、タスクの実行時間は延びる。 | 高 | はい |
| A2 | 2 件以上のときのデータ行は、component 名をキー、コマンドを値にした 1 行の JSON オブジェクトにし、1 件のときは今と同じ JSON 文字列にする。 | requirement.command-format の回答（json_object_by_component）による。復号した値がそのまま承認済みの文字列になり、行数も識別行も変わらず、component 名の改行もエスケープされる。 | 高 | はい |
| A3 | デザイン工程は省略する。 | design-step.recommendation の回答（decide_autonomously）による。変更はスクリプト、エージェント向けの文書、テストだけで、画面に関わる変更が無い。 | 低 | はい |
| A4 | コマンドのキーが無い component は、2 件以上のときもオブジェクトに空文字列で残す。 | 変更前のスクリプトが、1 件のときに無いキーを空文字列として扱っている（`build-launch-prompt.py` の `command_strings`）。回答の「値が空文字列の component は、そのコマンドが無いと読む」とも合う。 | 低 | はい |
| A5 | cd 接頭辞の形で実行できないコマンドの扱いは、既存の規則をコマンド 1 件ごとに当てはめ、残りのコマンドは実行する。 | 既存の規則は build / test / format ごとにコマンド 1 件を前提に書かれている。component 名を渡す形を選んだ理由に、実行できなかった component を報告に書けることが挙げられている。 | 中 | はい |
| A6 | `implement-phase.md` の「a component-count rejection」と、component の数での拒否を abort とする扱いは変えない。 | 0 件の拒否が残り、その文言を `tests/test_launch_prompt_script_docs.py` と `tests/test_final_path_correction_docs.py` が固定している。 | 低 | はい |

### 14.2 未確認・保留事項

該当なし

## 15. 参考資料

- SPEC.md: `feature-docs/multi-component-launch-prompt/SPEC.md`
