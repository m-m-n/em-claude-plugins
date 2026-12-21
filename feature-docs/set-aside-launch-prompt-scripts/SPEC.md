# Feature: set-aside-launch-prompt-scripts

## Overview

implement フェーズ Step I.2.a のタスクの worktree とブランチの退避（set-aside）・リトライ振り分けの観測・退避失敗の journal 記録を `em-workflow/scripts/set-aside-task.py` に、起動前チェックと implementer の起動プロンプトの生成を `em-workflow/scripts/build-launch-prompt.py` に移す。`em-workflow/references/implement-phase.md` の該当する文章は、これらのスクリプトの呼び出しとオーケストレーターに残る判断だけに縮める。要件は `REQUIREMENTS.md` を参照する。

## Objectives

- Step I.2.a のタスクの worktree とブランチの退避（およびリトライを振り分ける観測）を、文章からスクリプトに移す。
- 起動前のチェックと implementer の起動プロンプトの生成を、文章からスクリプトに移す。
- `em-workflow/references/implement-phase.md` の該当する文章を、それらのスクリプトの呼び出しと、オーケストレーターに残る判断だけに縮める。

## User Stories

### US1: 退避と観測をスクリプトで行う
オーケストレーターとして、タスクの worktree とブランチの退避と、リトライの振り分けに使う観測を `set-aside-task.py` で行いたい。

**Acceptance Criteria:**
- [ ] AC-1（FR1）: `set-aside-task.py` の退避モードは `{result: set_aside|nothing|failed, failed_op, git_message, retired_name}` を返し、決められた順に手順を実行し、最初の失敗で止まる。実行するどの git の引数リストにも、強制のオプションと `worktree remove` が含まれない。
- [ ] AC-2（FR2）: 観測モードは、両方の元があるときだけ `both_present` を真とし、3 つの部分的な状態ではそれぞれ偽を報告し、ディスク上の状態も ref も変えない。

### US2: 退避失敗をスクリプト経由で journal に記録する
オーケストレーターとして、終端でない退避失敗を `set-aside-task.py` の記録モードで journal に記録したい。

**Acceptance Criteria:**
- [ ] AC-3（FR3、FR4）: 記録モードは `journal-append-failed.py --reason set-aside-failed` をちょうど 1 回呼び、その結果を出力する。解決できないヘルパーと 0 以外の終了はデータとして報告する。退避モードは journal に書かない。
- [ ] AC-8（FR9）: `workflow-schema.md`、`implement-phase.md`、`journal-append-failed.py` の docstring が、記録モードを呼び出し元として記している。

### US3: 起動プロンプトをスクリプトで生成する
オーケストレーターとして、起動前チェックと起動プロンプトの生成を `build-launch-prompt.py` で行い、その出力をそのまま implementer に渡したい。

**Acceptance Criteria:**
- [ ] AC-4（FR7、NFR2）: `build-launch-prompt.py` は現在の構造でプロンプトを出力するか、制御文字・plan パス・複数 component による失敗では `{rejected: [T], reason}` を出力する。`is_safe_relative_path` と `path_segments` は `validate-worker-output.py` から読み込む。

### US4: implement-phase.md の文章を縮める
オーケストレーターとして、Step I.2.a / I.2.c の該当箇所をスクリプトの呼び出しと判断だけで読みたい。

**Acceptance Criteria:**
- [ ] AC-5（FR5、FR6、FR8、FR4）: Resume guard の文章は「リトライでは `both_present` なら同じ worktree を再利用し、そうでなければ `set-aside-task.py` を実行して作り直す」と読める。起動プロンプトの文章は「スクリプトの出力をそのまま渡し、rejected なら中止する」と読める。終端／非終端の記録の規則と、route-back で記録しない規則は保たれている。
- [ ] AC-6（NFR1）: 縮めた後の文章に、強制操作を実行しないという記述が残っている。
- [ ] AC-7（NFR3）: スクリプトのテストが存在し、スクリプトの実装前に失敗することが確かめられている。

## Technical Requirements

### Functional Requirements
- **FR1:** set-aside-task.py: 退避モード。`em-workflow/scripts/set-aside-task.py --project-root P --feature F --task T` はタスク T の worktree とブランチを退避する。`WT_ROOT` は `P/.claude/worktrees/em-workflow/F`。worktree の元は `$WT_ROOT/T` にエントリがあるとき存在し、ブランチの元は `refs/heads/em-workflow/F/T` が解決できるとき存在する。どちらの元も無いときは何も実行せず結果 `nothing` を返す。それ以外は次の手順をこの順に実行する。(1) 親チェック: `$WT_ROOT/retired` のエントリがシンボリックリンク（リンク切れを含む）であるか、ディレクトリでなければ失敗。(2) n の選択: `refs/heads/em-workflow/F/retired/T-n` が解決できず `$WT_ROOT/retired/T-n` にエントリが無い、1 以上の最小の整数（実行のたびに選び直す）。(3) `$WT_ROOT/retired` の作成。(4) worktree の元があるときだけ `git worktree move $WT_ROOT/T $WT_ROOT/retired/T-n`。(5) ブランチの元があるときだけ `git branch -m em-workflow/F/T em-workflow/F/retired/T-n`。最初に失敗した手順で止まり、何もリトライしない。強制の形や代替コマンドは実行せず、何も削除しない。JSON オブジェクト `{result: set_aside|nothing|failed, failed_op, git_message, retired_name}` を 1 つ出力する。`failed_op` は失敗した手順（親チェックを含む）の名前で、それ以外は null。`git_message` は git のメッセージ、または親チェックが失敗した理由で、それ以外は null。`retired_name` はこの実行で元を移動・改名した `T-n` の名前で、何も動かなければ null。このモードは journal に書かない。
- **FR2:** set-aside-task.py: 読み取り専用の観測モード。同じ `--project-root` / `--feature` / `--task` を取り、FR1 の 2 つの元の定義を使って、T の worktree の元とブランチの元が両方あるか（`both_present`）を報告する。書き込み操作も、状態を変える git コマンドも実行しない。
- **FR3:** set-aside-task.py: 記録モード。同じ `--project-root` / `--feature` / `--task` を取り、`journal-append-failed.py --journal P/.claude/worktrees/em-workflow/F/journal.jsonl --task T --reason set-aside-failed` を launch identity なしでちょうど 1 回呼ぶ。ヘルパーは `set-aside-task.py` 自身のディレクトリから解決し、それ以外の場所（カレントディレクトリからの相対パスを含む）からは解決しない。ヘルパーの結果（`appended` | `noop_terminal` | `launch_changed`）を出力する。ヘルパーが解決できない場合や 0 以外で終了した場合は、結果としてではなくデータとして出力に載せる。git コマンドは実行しない。
- **FR4:** 退避失敗を記録するタイミングは現状どおり。起動ループの後、エントリで起動したタスクが無く実行中のタスクも無いとき、その失敗は終端。終端の失敗は abort フェーズの終端（`failed_kind` decision）に進み、journal には何も記録しない。終端でない失敗それぞれについて、オーケストレーターは起動ループの後・journal の再読込の前に FR3 の記録モードを 1 回実行する。結果が `appended` の場合だけ T を launch op の `--set-aside-failed` に入れる。それ以外の結果、0 以外の終了、ヘルパーが解決できない場合はフェーズの報告に記録する。route-back の片付けは記録モードを実行しない。
- **FR5:** Resume guard とリトライの振り分けの短縮。リトライではオーケストレーターが FR2 の観測を実行する。`both_present` なら同じ worktree を再利用する。それ以外では FR1 の退避を実行し、退避の結果が `failed` でない場合だけ、現在の integration ブランチから既存の `git worktree add -b` で worktree とブランチを作り直す。退避が失敗したら T をエントリから外し、FR4 を適用する。Step I.2.c の退避失敗のリトライ（`retry_mode` clean）は引き続き退避→再作成の経路を通る。Step A.6 の、復元したタスクが残っている worktree を再利用する動作は変えない。
- **FR6:** route-back の片付けにスクリプトを使う。Step I.2.c の route-back の片付けは、route-back のコミットの後、リセットしたタスクごとに FR1 の退避モードを実行し、インラインの `git worktree move` / `git branch -m` を置き換える。`failed` の結果はタスク ID・`failed_op`・`git_message` とともにフェーズを終える報告に記録し、他のリセットしたタスクの退避は続ける。journal には記録しない。
- **FR7:** build-launch-prompt.py。`em-workflow/scripts/build-launch-prompt.py --project-root P --feature F --task T` は integration worktree の `feature-docs/F/workflow.yaml` を読む。`$WT_ROOT/T` の strict な realpath（すべての要素が存在すること）を正規の `worktree_path` とする。`worktree_path` が Unicode の Cc 文字、U+2028、U+2029 を含むと却下する。`tasks.T.plan` に plan パスの 4 規則を適用する: `is_safe_relative_path` が成り立ち `path_segments` が 1 つ以上の要素を返す / 結合したパスのどの要素もシンボリックリンクでない / realpath が `feature-docs/F` の realpath の内側にある / 格納値も解決後のパスも Cc 文字、U+2028、U+2029 を含まない。`is_safe_relative_path` と `path_segments` は `validate-worker-output.py` から読み込み、再実装しない。`project.components` にちょうど 1 つのエントリを要求し、複数なら却下する。成功時は現在と同じ構造でプロンプトのテキストを出力する: `# Task assignment` の見出し、現在の順の `task_id`・`worktree_path`・`task_plan_path`・`implementation_md_path`・`parent_branch`・`merge_script`・`tests_yaml_path`、`## Untrusted data` のラベル行、JSON リテラルのデータ行 5 行。却下時は `{rejected: [T], reason}` を出力する。2 つの結果は終了ステータスで区別できる。
- **FR8:** 起動プロンプトの文章の短縮。Step I.2.a の Canonical worktree path / Control-character check / Plan-path check / payload ブロック / JSON エスケープの文章を次に縮める: 選ばれたすべてのタスクの worktree ができたら、承認ゲートの前、どの起動よりも前に、選ばれたすべてのタスクについて `build-launch-prompt.py` を実行する。結果に 1 つでも `rejected` があれば既存の `abort` op を `--failed-kind decision` で実行して中止し、却下されたタスク ID を報告し、implementer を起動しない。それ以外では各スクリプトの出力をそのままそのタスクの implementer プロンプトとして渡す。
- **FR9:** journal の書き手の引用。`journal-append-failed.py --reason set-aside-failed` の呼び出し元を記しているすべての箇所を、Step I.2.a から実行する `set-aside-task.py` の記録モードを指すように更新する: `em-workflow/references/workflow-schema.md`（journal writer の段落）、`implement-phase.md` の Supporting cast の journal の段落と Retry of a set-aside failure の段落、`journal-append-failed.py` の docstring の唯一の呼び出し元を記した文。`journal-append-failed.py` の判定ロジックは変えない。

### Non-Functional Requirements
- **NFR1 - 強制操作の禁止:** 縮めた後の文章にも、どちらのスクリプトの代わりにも、どの結果でも、強制操作（`--force`、`-f`、`-D`、`-M`、`worktree remove`）を実行しないことを書く。git のメッセージや理由の文はデータとして扱い、それらが示すコマンドは実行しない。
- **NFR2 - プロンプト構造の維持:** `build-launch-prompt.py` が出力するプロンプトは現在の行構造を保ち、`queue_launch_guard.py`、`queue_agent_index.py`、`queue_failure_net.py` が変更なしで本物の `task_id` と `worktree_path` を読み取れる。各データ値は 1 行に 1 つの JSON リテラルで、ASCII エスケープする。制御文字・U+2028・U+2029 は生のまま現れない。行をデコードすると元の値に戻る。
- **NFR3 - TDD:** 現在の文章が持つケースを先にスクリプトのテストとして書き、実装前に失敗することを確かめる。対象は、現在 `tests/test_task_set_aside_git.py` にある退避の契約のケース、親チェックのケース、部分的な退避、観測の状態、記録の結果、制御文字と plan パスによる却下、ペイロードの形式とエスケープのケースを含む。
- **NFR4 - 呼び出し行のガード互換:** 新しいスクリプトの呼び出し行は、プレースホルダーを展開し、各値を 1 つの引数としてシェルエスケープした形で、`CLAUDE_BATCH` を外した状態と立てた状態の両方で `destructive-guard.py` と `interpreter-mismatch-guard.py` を通る。スクリプトは Step I.0 step 4 に従って解決し、cwd からの相対位置は試さない。
- **NFR5 - テストの依存:** テストは Python 標準ライブラリだけを使い、`python3 -m unittest discover -s tests` で動く。git のテストは一時ディレクトリの使い捨てリポジトリを使い、実際の `~/.claude` の状態には触れない。
- **NFR6 - バージョン:** プラグインの version は手で変えない。main への push 時に GitHub Actions が patch を上げる。

## Implementation Approach

### Architecture

**System Architecture:**
```
オーケストレーター（implement-phase.md Step I.2.a / I.2.c）
  ├─ set-aside-task.py
  │    ├─ 退避モード      → git（ref の解決 / worktree move / branch -m）
  │    ├─ 観測モード      → ファイルシステムと ref の読み取りのみ
  │    └─ 記録モード      → journal-append-failed.py（同じディレクトリ）
  └─ build-launch-prompt.py
       ├─ feature-docs/F/workflow.yaml の読み取り
       ├─ validate-worker-output.py（is_safe_relative_path / path_segments）
       └─ merge-task.sh（同じディレクトリ。merge_script の値）
```

**Component Diagram:**
```
set-aside-task.py      : 3 つのモードを持つ 1 つの CLI
build-launch-prompt.py : 起動前チェック + プロンプト出力の CLI
implement-phase.md     : 上記の呼び出しとオーケストレーターの判断
```

### Data Flow

```
リトライ:
  観測モード → both_present
    真 → 同じ worktree を再利用
    偽 → 退避モード → failed 以外 → git worktree add -b で再作成
                    → failed     → T をエントリから外す → FR4

起動ループの後（終端でない退避失敗ごと）:
  記録モード → appended → launch op の --set-aside-failed に T を入れる
             → それ以外 / 0 以外の終了 / ヘルパー解決不可 → フェーズの報告に記録

起動前:
  全タスクの build-launch-prompt.py → rejected が 1 つでもある → abort（--failed-kind decision）
                                   → すべて成功 → 出力をそのまま implementer プロンプトに
```

### API Design

CLI として定める。観測モードと記録モードのオプション名、および終了コードは前提 A-5 に基づき本 SPEC で決める。

#### Endpoint 1: set-aside-task.py 退避モード

**Request:**
```
python3 <scripts>/set-aside-task.py --project-root P --feature F --task T
```

**Response:**
```json
{"result": "set_aside", "failed_op": null, "git_message": null, "retired_name": "T-1"}
```

**Error Response:**
```json
{"result": "failed", "failed_op": "<失敗した手順>", "git_message": "<git のメッセージ、または親チェックの失敗理由>", "retired_name": null}
```

- 終了コード: `set_aside` と `nothing` は 0、`failed` は 1。

#### Endpoint 2: set-aside-task.py 観測モード

**Request:**
```
python3 <scripts>/set-aside-task.py --observe --project-root P --feature F --task T
```

**Response:**
```json
{"both_present": true}
```

- 終了コード: 0。

#### Endpoint 3: set-aside-task.py 記録モード

**Request:**
```
python3 <scripts>/set-aside-task.py --record-failure --project-root P --feature F --task T
```

**Response:**
```json
{"outcome": "appended", "error": null}
```
`outcome` は `appended` | `noop_terminal` | `launch_changed`。

**Error Response:**
```json
{"outcome": null, "error": "<ヘルパーが解決できない、または 0 以外で終了した内容>"}
```

- 終了コード: ヘルパーの結果を得たら 0、ヘルパーが解決できないか 0 以外で終了したら 1。
- `--observe` と `--record-failure` は同時に指定できない。どちらも無ければ退避モード。

#### Endpoint 4: build-launch-prompt.py

**Request:**
```
python3 <scripts>/build-launch-prompt.py --project-root P --feature F --task T
```

**Response:**
```
# Task assignment
（task_id / worktree_path / task_plan_path / implementation_md_path /
  parent_branch / merge_script / tests_yaml_path を現在の順で）
## Untrusted data
（JSON リテラルのデータ行 5 行。ASCII エスケープ）
```

- `build_command` / `test_command` / `format_command` が単一の component に無い場合は `""`（前提 A-3）。
- `merge_script` は `build-launch-prompt.py` の隣の `merge-task.sh`（前提 A-4）。

**Error Response:**
```json
{"rejected": ["T"], "reason": "<却下の理由>"}
```

- 終了コード: プロンプトを出力したら 0、却下したら 1。
- 却下の条件: `worktree_path` の Cc・U+2028・U+2029、plan パスの 4 規則の違反、`project.components` が 0 個（前提 A-3）または複数。

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/scripts/journal-append-failed.py`: 記録モードが呼ぶ。判定ロジックは変えない。
- `em-workflow/scripts/validate-worker-output.py`: `is_safe_relative_path` / `path_segments` を読み込む。
- `em-workflow/scripts/merge-task.sh`: `merge_script` の値。
- `queue_launch_guard.py` / `queue_agent_index.py` / `queue_failure_net.py`: 出力プロンプトを読む。変更しない。
- `destructive-guard.py` / `interpreter-mismatch-guard.py`: 呼び出し行が通ること。

**External Dependencies:**
- git
- Python 標準ライブラリ（テストを含む）

### File Structure

```
em-workflow/
├── scripts/
│   ├── set-aside-task.py            # 新規
│   ├── build-launch-prompt.py       # 新規
│   └── journal-append-failed.py     # docstring の呼び出し元の文だけ変更
└── references/
    ├── implement-phase.md           # Step I.2.a / I.2.c / Resume guard / Supporting cast / Retry of a set-aside failure
    └── workflow-schema.md           # journal writer の段落
tests/                               # 新しいスクリプトのテストとドキュメント契約テスト
```

変更しないもの: I.2.b step 4 の `cleanup-task.py` の文章と `tests/test_implement_phase_step4_cleanup_script.py`（前提 A-6）。コマンド承認ゲート（`bash_guard.py`）、バックグラウンドの Task 起動、プロジェクトルートへの cd、`git worktree add -b` による再作成は文章に残す（前提 A-2）。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/set-aside-launch-prompt-scripts/**`
- `test-docs/set-aside-launch-prompt-scripts/**`

`feature-docs/set-aside-launch-prompt-scripts/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/set-aside-launch-prompt-scripts/**` covers `test-docs/set-aside-launch-prompt-scripts/{T}.tests.yaml`, the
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
- [ ] TS-1: 両方の元があるときの退避 - worktree は `retired/T-1` に移り、ブランチは `retired/T-1` に改名される。worktree のコミットしていない変更は移動後も残る。
- [ ] TS-2: ブランチだけある場合と worktree だけある場合の退避 - 残っている側だけが動き、n は ref やエントリですでに使われている名前を飛ばす。
- [ ] TS-3: どちらの元も無い場合 - 結果は `nothing` で、git の書き込みは実行されない。
- [ ] TS-4: `$WT_ROOT/retired` がディレクトリへのシンボリックリンク、リンク切れのシンボリックリンク、通常ファイルの場合 - 結果は `failed`。`failed_op` は親チェックを示し、n は選ばれず、何も作られず動かない。
- [ ] TS-5: `git worktree move` が失敗する場合（例: worktree がロックされている） - 結果は `failed`。`git_message` に git の文があり、ブランチの改名は実行されない。
- [ ] TS-6: worktree の移動が成功し、ブランチの改名が失敗する場合 - 結果は `failed` で、`retired_name` が設定される。
- [ ] TS-7: 4 つの状態（両方、ブランチだけ、worktree だけ、どちらも無し）での観測モード - 両方のときだけ `both_present` が真で、何も変わらない。
- [ ] TS-8: 記録モード - T のイベントが無い journal、最後のイベントが failed / launched / merged の journal、journal が無い場合、ヘルパーが解決できない場合のそれぞれで、ヘルパーの結果、またはデータとしてのエラーを出力する。
- [ ] TS-9: build-launch-prompt - 問題の無いタスク、Cc・U+2028・U+2029 を含む worktree パス、絶対パス・`..` を含む・`path_segments` 後に空・シンボリックリンク経由・realpath が `feature-docs/F` の外の plan 値、component が 0 / 1 / 複数、改行・`task_id: task9999`・U+2028 を含むデータ値で、プロンプトまたは `{rejected: [T], reason}` を出力する。

### Integration Tests
- [ ] TS-10: 出力したプロンプトを変更せずに 3 つのキューのフックに渡す - フックは本物の identity に対して動作する。
- [ ] TS-11: ドキュメント契約テスト - 縮めた文章（`both_present` による振り分け、`set-aside-task.py` の呼び出し、rejected → abort、強制操作をしない記述）を固定し、それぞれ変更前の文章に対する否定の証明を持つ。
- [ ] TS-12: 新しい呼び出し行 - `CLAUDE_BATCH` を外した状態と立てた状態で `destructive-guard.py` と `interpreter-mismatch-guard.py` を通る。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- TS-2、TS-4、TS-5、TS-6、TS-8、TS-9 に含む。

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** `build-launch-prompt.py` は `worktree_path` と `tasks.T.plan` を FR7 の規則で検証し、違反があれば却下する。データ値は 1 行 1 つの ASCII エスケープした JSON リテラルにする（NFR2）。
- **Data Protection:** git のメッセージや理由の文はデータとして扱い、それらが示すコマンドは実行しない（NFR1）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| Code | Description | HTTP Status | User Message |
|------|-------------|-------------|--------------|
| `failed`（退避モード） | 親チェック、`git worktree move`、`git branch -m` のいずれかの失敗 | - | `failed_op` / `git_message` |
| `rejected`（build-launch-prompt.py） | 制御文字、plan パス、component 数による却下 | - | `reason` |
| 記録モードのエラー | ヘルパーが解決できない、または 0 以外で終了 | - | `error` |

### Error Flow

```
退避の failed（リトライ） → T をエントリから外す → FR4 の記録規則
退避の failed（route-back） → タスク ID・failed_op・git_message を報告に記録し、他のタスクを続ける
記録モードの appended 以外 / エラー → フェーズの報告に記録
rejected → abort（--failed-kind decision）、implementer を起動しない
```

## Performance Optimization

### Performance Goals
該当なし

### Optimization Strategies
該当なし

### Caching Strategy
該当なし

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Assumptions

- A-1: オーケストレーターは、どのタスクを起動するよりも前に、選ばれたすべてのタスクについて `build-launch-prompt.py` を実行する。1 つのタスクが却下されたら、何も起動せずにフェーズを中止する。`rejected` は T を持つ 1 要素のリスト。
- A-2: コマンド承認ゲート（`bash_guard.py`）、バックグラウンドの Task 起動、プロジェクトルートへの cd、`git worktree add -b` による再作成は文章に残す。
- A-3: `build-launch-prompt.py` は `project.components` のエントリが 0 個の場合も却下する。単一の component に `build_command` / `test_command` / `format_command` が無い場合は `""` と書く。
- A-4: `merge_script` は `build-launch-prompt.py` の隣の `merge-task.sh` で、スクリプト自身のディレクトリから解決する。
- A-5: 観測モードと記録モードの正確なオプション名と、終了コードは SPEC で決める（API Design に記載）。
- A-6: I.2.b step 4 の `cleanup-task.py` の文章と `tests/test_implement_phase_step4_cleanup_script.py` は変更しない。

## References

- Requirements: `feature-docs/set-aside-launch-prompt-scripts/REQUIREMENTS.md`
- `em-workflow/references/implement-phase.md`
- `em-workflow/references/workflow-schema.md`
- `tests/test_task_set_aside_git.py`
