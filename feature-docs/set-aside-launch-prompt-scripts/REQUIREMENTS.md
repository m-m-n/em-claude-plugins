---
title: "set-aside-launch-prompt-scripts"
created_date: 2026-12-16
status: draft
---

# set-aside-launch-prompt-scripts - 要件定義書

## 1. 概要

### 1.1 背景
`em-workflow/references/implement-phase.md` の Step I.2.a では、タスクの worktree とブランチの退避（set-aside）、リトライの振り分けに使う観測、起動前のチェック、implementer の起動プロンプトの生成を文章で記述している。

### 1.2 目的
- Step I.2.a のタスクの worktree とブランチの退避（およびリトライを振り分ける観測）を、文章からスクリプトに移す。
- 起動前のチェックと implementer の起動プロンプトの生成を、文章からスクリプトに移す。
- `em-workflow/references/implement-phase.md` の該当する文章を、それらのスクリプトの呼び出しと、オーケストレーターに残る判断だけに縮める。

### 1.3 スコープ
- 新規スクリプト `em-workflow/scripts/set-aside-task.py`（退避モード・観測モード・記録モード）
- 新規スクリプト `em-workflow/scripts/build-launch-prompt.py`
- `em-workflow/references/implement-phase.md` の Step I.2.a / Step I.2.c / Resume guard / Supporting cast の journal の段落 / Retry of a set-aside failure の段落
- `em-workflow/references/workflow-schema.md` の journal writer の段落
- `journal-append-failed.py` の docstring の、唯一の呼び出し元を記した文
- 上記のテスト

スコープ外:
- I.2.b step 4 の `cleanup-task.py` の文章と `tests/test_implement_phase_step4_cleanup_script.py`（前提 A-6）
- コマンド承認ゲート（`bash_guard.py`）、バックグラウンドの Task 起動、プロジェクトルートへの cd、`git worktree add -b` による再作成（文章に残す。前提 A-2）

## 2. ビジネス要件

### 2.1 ビジネス目標
1.2 の 3 点。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| オーケストレーター | em-workflow の implement フェーズを進める主体。Step I.2.a / I.2.c でスクリプトを呼び出す |

### 2.3 期待される効果
- 退避・観測・記録・起動プロンプトの生成がスクリプトで行われる。
- `implement-phase.md` の該当箇所がスクリプトの呼び出しと判断だけになる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | リトライ時の worktree の再利用・退避・再作成 | オーケストレーター | 高 |
| UC02 | 退避失敗の journal への記録 | オーケストレーター | 高 |
| UC03 | implementer の起動プロンプトの生成 | オーケストレーター | 高 |
| UC04 | route-back 後の片付け | オーケストレーター | 高 |

### 3.2 ユースケース詳細

#### UC01: リトライ時の worktree の再利用・退避・再作成

**アクター**: オーケストレーター

**事前条件**:
- タスク T がリトライ対象として選ばれている。

**基本フロー**:
1. `set-aside-task.py` の観測モード（FR2）を実行する。
2. `both_present` が真なら、同じ worktree を再利用する。
3. 偽なら、`set-aside-task.py` の退避モード（FR1）を実行する。
4. 退避の結果が `failed` でなければ、現在の integration ブランチから既存の `git worktree add -b` で worktree とブランチを作り直す。

**代替フロー**:
- 退避の結果が `failed` の場合、T をエントリから外し、FR4 を適用する。

**事後条件**:
- T の worktree が再利用されるか作り直されている。または T がエントリから外れている。

#### UC02: 退避失敗の journal への記録

**アクター**: オーケストレーター

**事前条件**:
- 起動ループ中に退避が `failed` になったタスクがある。

**基本フロー**:
1. 起動ループの後、終端かどうかを判定する（エントリで起動したタスクが無く、実行中のタスクも無い場合が終端）。
2. 終端でない失敗それぞれについて、起動ループの後・journal の再読込の前に、`set-aside-task.py` の記録モード（FR3）を 1 回実行する。
3. 結果が `appended` の場合だけ、T を launch op の `--set-aside-failed` に入れる。

**代替フロー**:
- 終端の失敗は abort フェーズの終端（`failed_kind` decision）に進み、journal には何も記録しない。
- `appended` 以外の結果、0 以外の終了、ヘルパーが解決できない場合は、フェーズの報告に記録する。

**事後条件**:
- 終端でない退避失敗が journal に記録されているか、記録できなかったことがフェーズの報告に残っている。

#### UC03: implementer の起動プロンプトの生成

**アクター**: オーケストレーター

**事前条件**:
- 選ばれたすべてのタスクの worktree が存在する。

**基本フロー**:
1. 承認ゲートの前、どの起動よりも前に、選ばれたすべてのタスクについて `build-launch-prompt.py` を実行する。
2. どれも `rejected` でなければ、各スクリプトの出力をそのままそのタスクの implementer プロンプトとして渡す。

**代替フロー**:
- 1 つでも `rejected` があれば、既存の `abort` op（`--failed-kind decision`）で中止し、却下されたタスク ID を報告し、implementer を起動しない。

**事後条件**:
- すべてのタスクに起動プロンプトがあるか、何も起動されずにフェーズが中止されている。

#### UC04: route-back 後の片付け

**アクター**: オーケストレーター

**事前条件**:
- Step I.2.c で route-back のコミットが済んでいる。

**基本フロー**:
1. リセットしたタスクごとに `set-aside-task.py` の退避モード（FR1）を実行する。

**代替フロー**:
- 結果が `failed` の場合、タスク ID・`failed_op`・`git_message` をフェーズを終える報告に記録し、他のリセットしたタスクの退避を続ける。

**事後条件**:
- journal には何も記録されていない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | set-aside-task.py: 退避モード | タスクの worktree とブランチを retired 配下へ退避する | 高 |
| FR2 | set-aside-task.py: 読み取り専用の観測モード | worktree とブランチが両方あるかを報告する | 高 |
| FR3 | set-aside-task.py: 記録モード | `journal-append-failed.py --reason set-aside-failed` を 1 回呼ぶ | 高 |
| FR4 | 退避失敗を記録するタイミングは現状どおり | 終端／非終端の判定と記録の規則を保つ | 高 |
| FR5 | Resume guard とリトライの振り分けの短縮 | 観測→再利用、または退避→再作成 | 高 |
| FR6 | route-back の片付けにスクリプトを使う | インラインの `git worktree move` / `git branch -m` を置き換える | 高 |
| FR7 | build-launch-prompt.py | 起動前チェックと起動プロンプトの生成 | 高 |
| FR8 | 起動プロンプトの文章の短縮 | スクリプト出力をそのまま渡す。rejected なら中止 | 高 |
| FR9 | journal の書き手の引用 | 呼び出し元の記述を記録モードに更新する | 中 |

### 4.2 機能詳細

#### FR1: set-aside-task.py: 退避モード

**説明**: `em-workflow/scripts/set-aside-task.py --project-root P --feature F --task T` は、タスク T の worktree とブランチを退避する。

- `WT_ROOT` は `P/.claude/worktrees/em-workflow/F`。
- worktree の元は、`$WT_ROOT/T` にエントリがあるとき存在する。
- ブランチの元は、`refs/heads/em-workflow/F/T` が解決できるとき存在する。
- どちらの元も無いときは何も実行せず、結果 `nothing` を返す。
- それ以外のときは、次の手順をこの順に実行する。
  1. 親チェック: `$WT_ROOT/retired` のエントリがシンボリックリンク（リンク切れを含む）であるか、ディレクトリでなければ失敗。
  2. n の選択: `refs/heads/em-workflow/F/retired/T-n` が解決できず、`$WT_ROOT/retired/T-n` にエントリが無い、1 以上の最小の整数。実行のたびに選び直す。
  3. `$WT_ROOT/retired` の作成。
  4. `git worktree move $WT_ROOT/T $WT_ROOT/retired/T-n`（worktree の元があるときだけ）。
  5. `git branch -m em-workflow/F/T em-workflow/F/retired/T-n`（ブランチの元があるときだけ）。

**入力**:
- `--project-root`: パス - P
- `--feature`: 文字列 - F
- `--task`: 文字列 - T

**出力**: JSON オブジェクト 1 つ
- `result`: `set_aside` | `nothing` | `failed`
- `failed_op`: 文字列 | null - 失敗した手順の名前（親チェックを含む）。失敗以外は null
- `git_message`: 文字列 | null - git のメッセージ、または親チェックが失敗した理由。それ以外は null
- `retired_name`: 文字列 | null - この実行で元を移動・改名したときの `T-n` の名前。何も動かなければ null

**ビジネスルール**:
- 最初に失敗した手順で止まり、何もリトライしない。
- 強制の形や代替コマンドは実行しない。何も削除しない。
- このモードは journal に書かない。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 親チェックの失敗 | `$WT_ROOT/retired` がシンボリックリンク（リンク切れを含む）、またはディレクトリでない | `result: failed`。`failed_op` に親チェックを入れ、`git_message` に理由を入れる |
| worktree の移動の失敗 | `git worktree move` が失敗 | `result: failed`。`git_message` に git のメッセージを入れ、ブランチの改名は実行しない |
| ブランチの改名の失敗 | worktree の移動は成功し、`git branch -m` が失敗 | `result: failed`。`retired_name` を設定する |

#### FR2: set-aside-task.py: 読み取り専用の観測モード

**説明**: 同じ `--project-root` / `--feature` / `--task` を取る読み取り専用の観測モード。FR1 の 2 つの元の定義を使い、T の worktree の元とブランチの元が両方あるか（`both_present`）を報告する。

**出力**:
- `both_present`: 真偽値

**ビジネスルール**:
- 書き込み操作も、状態を変える git コマンドも実行しない。

#### FR3: set-aside-task.py: 記録モード

**説明**: 同じ `--project-root` / `--feature` / `--task` を取る記録モード。`journal-append-failed.py --journal P/.claude/worktrees/em-workflow/F/journal.jsonl --task T --reason set-aside-failed` を、launch identity を付けずにちょうど 1 回呼ぶ。

**出力**:
- ヘルパーの結果（`appended` | `noop_terminal` | `launch_changed`）

**ビジネスルール**:
- ヘルパーは `set-aside-task.py` 自身のディレクトリから解決し、それ以外の場所（カレントディレクトリからの相対パスを含む）からは解決しない。
- ヘルパーが解決できない場合、または 0 以外で終了した場合は、結果としてではなくデータとして出力に載せる。
- git コマンドは実行しない。

#### FR4: 退避失敗を記録するタイミングは現状どおり

**説明**: Step I.2.a は、退避失敗をいつ記録するかについて現在の規則を保つ。

**ビジネスルール**:
- 起動ループの後、エントリで起動したタスクが無く、実行中のタスクも無いとき、その失敗は終端。
- 終端の失敗は abort フェーズの終端（`failed_kind` decision）に進み、journal には何も記録しない。
- 終端でない失敗それぞれについて、オーケストレーターは起動ループの後・journal の再読込の前に、FR3 の記録モードを 1 回実行する。
- 結果が `appended` の場合だけ、T を launch op の `--set-aside-failed` に入れる。
- それ以外の結果、0 以外の終了、ヘルパーが解決できない場合は、フェーズの報告に記録する。
- route-back の片付けは記録モードを実行しない。

#### FR5: Resume guard とリトライの振り分けの短縮

**説明**: Resume guard の文章を次の内容に縮める。

- リトライでは、オーケストレーターは FR2 の観測を実行する。
- `both_present` なら同じ worktree を再利用する。
- それ以外では FR1 の退避を実行し、退避の結果が `failed` でない場合だけ、現在の integration ブランチから既存の `git worktree add -b` で worktree とブランチを作り直す。
- 退避が失敗したら T をエントリから外し、FR4 を適用する。

**ビジネスルール**:
- Step I.2.c の退避失敗のリトライ（`retry_mode` clean）は、引き続き退避→再作成の経路を通る。
- Step A.6 の、復元したタスクが残っている worktree を再利用する動作は変えない。

#### FR6: route-back の片付けにスクリプトを使う

**説明**: Step I.2.c の route-back の片付けは、route-back のコミットの後、リセットしたタスクごとに FR1 の退避モードを実行する。インラインの `git worktree move` / `git branch -m` を置き換える。

**ビジネスルール**:
- `failed` の結果は、タスク ID・`failed_op`・`git_message` とともに、フェーズを終える報告に記録する。他のリセットしたタスクの退避は続ける。
- journal には記録しない。

#### FR7: build-launch-prompt.py

**説明**: `em-workflow/scripts/build-launch-prompt.py --project-root P --feature F --task T` は、integration worktree の `feature-docs/F/workflow.yaml` を読み、起動前チェックを行って起動プロンプトを出力する。

**入力**:
- `--project-root`: パス - P
- `--feature`: 文字列 - F
- `--task`: 文字列 - T

**出力**:
- 成功時: プロンプトのテキスト。構造は現在と同じ。
  - `# Task assignment` の見出し
  - `task_id`、`worktree_path`、`task_plan_path`、`implementation_md_path`、`parent_branch`、`merge_script`、`tests_yaml_path`（現在の順）
  - `## Untrusted data` のラベル行
  - JSON リテラルのデータ行 5 行
- 却下時: `{rejected: [T], reason}`
- 2 つの結果は終了ステータスで区別できる。

**ビジネスルール**:
- `$WT_ROOT/T` の strict な realpath（すべての要素が存在すること）を正規の `worktree_path` とする。
- `is_safe_relative_path` と `path_segments` は `validate-worker-output.py` から読み込み、再実装しない。
- `project.components` にちょうど 1 つのエントリを要求する。
- 単一の component に `build_command` / `test_command` / `format_command` が無い場合は `""` と書く（前提 A-3）。
- `merge_script` は `build-launch-prompt.py` の隣の `merge-task.sh` で、スクリプト自身のディレクトリから解決する（前提 A-4）。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| `worktree_path` | Unicode の Cc 文字、U+2028、U+2029 を含まない | `{rejected: [T], reason}` |
| `tasks.T.plan` | `is_safe_relative_path` が成り立ち、`path_segments` が 1 つ以上の要素を返す | `{rejected: [T], reason}` |
| `tasks.T.plan` | 結合したパスのどの要素もシンボリックリンクでない | `{rejected: [T], reason}` |
| `tasks.T.plan` | realpath が `feature-docs/F` の realpath の内側にある | `{rejected: [T], reason}` |
| `tasks.T.plan` | 格納値も解決後のパスも Cc 文字、U+2028、U+2029 を含まない | `{rejected: [T], reason}` |
| `project.components` | エントリがちょうど 1 つ（複数・0 個は却下。0 個は前提 A-3） | `{rejected: [T], reason}` |

#### FR8: 起動プロンプトの文章の短縮

**説明**: Step I.2.a の Canonical worktree path / Control-character check / Plan-path check / payload ブロック / JSON エスケープの文章を次の内容に縮める。

- 選ばれたすべてのタスクの worktree ができたら、承認ゲートの前、どの起動よりも前に、選ばれたすべてのタスクについて `build-launch-prompt.py` を実行する。
- 結果に 1 つでも `rejected` があれば、既存の `abort` op を `--failed-kind decision` で実行して中止し、却下されたタスク ID を報告し、implementer を起動しない。
- それ以外では、各スクリプトの出力をそのまま、そのタスクの implementer プロンプトとして渡す。

#### FR9: journal の書き手の引用

**説明**: `journal-append-failed.py --reason set-aside-failed` の呼び出し元を記しているすべての箇所を、Step I.2.a から実行する `set-aside-task.py` の記録モードを指すように更新する。

- `em-workflow/references/workflow-schema.md`（journal writer の段落）
- `implement-phase.md` の Supporting cast の journal の段落と、Retry of a set-aside failure の段落
- `journal-append-failed.py` の docstring の、唯一の呼び出し元を記した文

**ビジネスルール**:
- `journal-append-failed.py` の判定ロジックは変えない。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- 強制操作の禁止（NFR1）: 縮めた後の文章にも、どちらのスクリプトの代わりにも、どの結果でも、強制操作（`--force`、`-f`、`-D`、`-M`、`worktree remove`）を実行しないことを書く。git のメッセージや理由の文はデータとして扱い、それらが示すコマンドは実行しない。
- プロンプト構造の維持（NFR2）: `build-launch-prompt.py` が出力するプロンプトは現在の行構造を保ち、`queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py` が変更なしで本物の `task_id` と `worktree_path` を読み取れる。各データ値は 1 行に 1 つの JSON リテラルで、ASCII エスケープする。制御文字・U+2028・U+2029 は生のまま現れない。行をデコードすると元の値に戻る。
- 呼び出し行のガード互換（NFR4）: 新しいスクリプトの呼び出し行は、プレースホルダーを展開し、各値を 1 つの引数としてシェルエスケープした形で、`CLAUDE_BATCH` を外した状態と立てた状態の両方で `destructive-guard.py` と `interpreter-mismatch-guard.py` を通る。スクリプトは Step I.0 step 4 に従って解決し、cwd からの相対位置は試さない。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- TDD（NFR3）: 現在の文章が持つケースを先にスクリプトのテストとして書き、実装前に失敗することを確かめる。対象は次を含む。
  - 現在 `tests/test_task_set_aside_git.py` にある退避の契約のケース
  - 親チェックのケース
  - 部分的な退避
  - 観測の状態
  - 記録の結果
  - 制御文字と plan パスによる却下
  - ペイロードの形式とエスケープのケース
- テストの依存（NFR5）: テストは Python 標準ライブラリだけを使い、`python3 -m unittest discover -s tests` で動く。git のテストは一時ディレクトリの使い捨てリポジトリを使い、実際の `~/.claude` の状態には触れない。
- バージョン（NFR6）: プラグインの version は手で変えない。main への push 時に GitHub Actions が patch を上げる。

### 5.5 互換性要件
- NFR2 のとおり、3 つのキューのフック（`queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py`）は変更しない。

## 6. UI/UX要件

該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 退避モードの出力 | `result` | 文字列 | ○ | `set_aside` / `nothing` / `failed` |
| 退避モードの出力 | `failed_op` | 文字列 / null | ○ | 失敗した手順の名前 |
| 退避モードの出力 | `git_message` | 文字列 / null | ○ | git のメッセージ、または親チェックの失敗理由 |
| 退避モードの出力 | `retired_name` | 文字列 / null | ○ | この実行で使った `T-n` |
| 観測モードの出力 | `both_present` | 真偽値 | ○ | 2 つの元が両方あるか |
| 却下の出力 | `rejected` | 配列 | ○ | T だけを持つ 1 要素の配列（前提 A-1） |
| 却下の出力 | `reason` | 文字列 | ○ | 却下の理由 |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| git | `git worktree move` / `git branch -m` / ref の解決 | worktree とブランチ |
| `journal-append-failed.py` | 記録モードからの呼び出し | `set-aside-failed` の journal 記録 |
| `validate-worker-output.py` | `build-launch-prompt.py` からの読み込み | `is_safe_relative_path` / `path_segments` |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- スクリプトは強制の形・代替コマンドを実行せず、何も削除しない（FR1、NFR1）。
- テストは Python 標準ライブラリだけを使う（NFR5）。

### 9.2 ビジネス上の制約
- なし

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/set-aside-launch-prompt-scripts/**`
- `test-docs/set-aside-launch-prompt-scripts/**`

`feature-docs/set-aside-launch-prompt-scripts/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/set-aside-launch-prompt-scripts/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/set-aside-launch-prompt-scripts/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
なし

### 10.2 ビジネスリスク
なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1（FR1）: `set-aside-task.py` の退避モードは `{result: set_aside|nothing|failed, failed_op, git_message, retired_name}` を返し、決められた順に手順を実行し、最初の失敗で止まる。実行するどの git の引数リストにも、強制のオプションと `worktree remove` が含まれない。
- [ ] AC-2（FR2）: 観測モードは、両方の元があるときだけ `both_present` を真とし、3 つの部分的な状態ではそれぞれ偽を報告し、ディスク上の状態も ref も変えない。
- [ ] AC-3（FR3、FR4）: 記録モードは `journal-append-failed.py --reason set-aside-failed` をちょうど 1 回呼び、その結果を出力する。解決できないヘルパーと 0 以外の終了はデータとして報告する。退避モードは journal に書かない。
- [ ] AC-4（FR7、NFR2）: `build-launch-prompt.py` は現在の構造でプロンプトを出力するか、制御文字・plan パス・複数 component による失敗では `{rejected: [T], reason}` を出力する。`is_safe_relative_path` と `path_segments` は `validate-worker-output.py` から読み込む。
- [ ] AC-5（FR5、FR6、FR8、FR4）: Resume guard の文章は「リトライでは `both_present` なら同じ worktree を再利用し、そうでなければ `set-aside-task.py` を実行して作り直す」と読める。起動プロンプトの文章は「スクリプトの出力をそのまま渡し、rejected なら中止する」と読める。終端／非終端の記録の規則と、route-back で記録しない規則は保たれている。
- [ ] AC-6（NFR1）: 縮めた後の文章に、強制操作を実行しないという記述が残っている。
- [ ] AC-7（NFR3）: スクリプトのテストが存在し、スクリプトの実装前に失敗することが確かめられている。
- [ ] AC-8（FR9）: `workflow-schema.md`、`implement-phase.md`、`journal-append-failed.py` の docstring が、記録モードを呼び出し元として記している。

### 11.2 KPI
なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 両方の元があるときの退避。worktree は `retired/T-1` に移り、ブランチは `retired/T-1` に改名される。worktree のコミットしていない変更は移動後も残る。
- [ ] 正常系: ブランチだけある場合と worktree だけある場合の退避。残っている側だけが動き、n は ref やエントリですでに使われている名前を飛ばす。
- [ ] 正常系: どちらの元も無い場合は `nothing` で、git の書き込みは実行されない。
- [ ] 異常系: `$WT_ROOT/retired` がディレクトリへのシンボリックリンク、リンク切れのシンボリックリンク、通常ファイルの場合は `failed`。`failed_op` は親チェックを示し、n は選ばれず、何も作られず動かない。
- [ ] 異常系: `git worktree move` が失敗する（例: worktree がロックされている）場合は `failed`。`git_message` に git の文があり、ブランチの改名は実行されない。
- [ ] 異常系: worktree の移動が成功し、ブランチの改名が失敗する場合は `failed` で、`retired_name` が設定される。
- [ ] 正常系: 4 つの状態（両方、ブランチだけ、worktree だけ、どちらも無し）での観測モード。
- [ ] 正常系／異常系: T のイベントが無い journal、最後のイベントが failed / launched / merged の journal、journal が無い場合、ヘルパーが解決できない場合の記録モード。
- [ ] 正常系／異常系／境界値: `build-launch-prompt` について、問題の無いタスク、Cc・U+2028・U+2029 を含む worktree パス、絶対パス・`..` を含む・`path_segments` 後に空・シンボリックリンク経由・realpath が `feature-docs/F` の外の plan 値、component が 0 / 1 / 複数、改行・`task_id: task9999`・U+2028 を含むデータ値。
- [ ] セキュリティ: 出力したプロンプトを変更せずに 3 つのキューのフックに渡し、フックが本物の identity に対して動作する。
- [ ] 正常系／異常系: ドキュメント契約テストが縮めた文章（`both_present` による振り分け、`set-aside-task.py` の呼び出し、rejected → abort、強制操作をしない記述）を固定し、それぞれ変更前の文章に対する否定の証明を持つ。
- [ ] セキュリティ: 新しい呼び出し行が、`CLAUDE_BATCH` を外した状態と立てた状態で `destructive-guard.py` と `interpreter-mismatch-guard.py` を通る。
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| `WT_ROOT` | `P/.claude/worktrees/em-workflow/F` |
| worktree の元 | `$WT_ROOT/T` にあるエントリ |
| ブランチの元 | `refs/heads/em-workflow/F/T` |
| 退避（set-aside） | worktree を `$WT_ROOT/retired/T-n` へ移し、ブランチを `em-workflow/F/retired/T-n` へ改名すること |
| 親チェック | `$WT_ROOT/retired` がシンボリックリンクでなく、エントリがあればディレクトリであることの確認 |
| 終端の失敗 | 起動ループの後、エントリで起動したタスクが無く、実行中のタスクも無いときの退避失敗 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] requirement.multi-component-commands: `build-launch-prompt.py` は `project.components` にちょうど 1 つのエントリを要求し、複数なら却下する（FR7）。
- [x] requirement.script-locator-args: スクリプトは `--project-root` / `--feature` / `--task` を取り、Step I.0 step 4 に従って解決する（FR1、FR7、NFR4）。
- [x] requirement.set-aside-journal-record: 退避失敗の journal 記録は `set-aside-task.py` の記録モードで行い、退避モードは journal に書かない（FR1、FR3、FR4）。
- [x] requirement.retry-observation-source: リトライの振り分けは `set-aside-task.py` の観測モードの `both_present` で行う（FR2、FR5）。
- [x] requirement.cleanup-step4-scope: I.2.b step 4 の `cleanup-task.py` の文章とテストは範囲外（前提 A-6）。

### 14.2 未確認・保留事項
- なし

### 14.3 前提

- A-1: オーケストレーターは、どのタスクを起動するよりも前に、選ばれたすべてのタスクについて `build-launch-prompt.py` を実行する。1 つのタスクが却下されたら、何も起動せずにフェーズを中止する。`rejected` は T を持つ 1 要素のリスト。
- A-2: コマンド承認ゲート（`bash_guard.py`）、バックグラウンドの Task 起動、プロジェクトルートへの cd、`git worktree add -b` による再作成は文章に残す。
- A-3: `build-launch-prompt.py` は `project.components` のエントリが 0 個の場合も却下する。単一の component に `build_command` / `test_command` / `format_command` が無い場合は `""` と書く。
- A-4: `merge_script` は `build-launch-prompt.py` の隣の `merge-task.sh` で、スクリプト自身のディレクトリから解決する。
- A-5: 観測モードと記録モードの正確なオプション名と、終了コードは SPEC で決める。
- A-6: I.2.b step 4 の `cleanup-task.py` の文章と `tests/test_implement_phase_step4_cleanup_script.py` は変更しない。

## 15. 参考資料

- `em-workflow/references/implement-phase.md`: Step I.0 / I.2.a / I.2.c / A.6
- `em-workflow/references/workflow-schema.md`: journal writer の段落
- `tests/test_task_set_aside_git.py`: 現在の退避の契約のケース
