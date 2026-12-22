---
title: "git-binding-change-stop"
created_date: 2026-12-20
status: draft
---

# git-binding-change-stop - 要件定義書

## 1. 概要

### 1.1 背景

- `scripts/scope-verify.py` は、ディスパッチ前後で有効な git 設定ファイル・hooks などの中身のハッシュが一致することを求め、変わっていれば exit 2「the worktree's git directory binding changed」で止める。
- `.git/config` は worktree 間で共有されるため、並列で動く別の batch の `git push -u`（upstream 設定の追加）や `git branch -D`（節の削除）でも書き換わる。
- 事例: 2026-12-20 21:04:00 JST、ある feature の create-plan で計画担当のディスパッチ中に、別の feature の batch が完了処理で `git push -u` を実行し、`.git/config` が書き換わった。ディスパッチ中の run は `unmapped_stop` で止まった。
- 停止理由が定義外のため、再実行で再開できることが伝わらない。片付け（未採用の出力の除去、run を failed にする処理）も人か triage 任せになっている。

### 1.2 目的

- サブエージェントのディスパッチ中に共有の git 設定ファイルの中身だけが変わって scope verification が止まったとき、`unmapped_stop` ではなく専用の停止理由で止める。
- 停止前にその run の未採用の出力を片付け、run の記録を再実行できる状態にしてコミットする。
- 停止の報告と batch の構造化結果で、原因と「再実行で再開できる」ことを伝え、loop-develop が停止理由を機械的に識別できるようにする。

### 1.3 スコープ

対象:

- `scripts/scope-verify.py` compare の `binding_changed` 判定（FR1）
- `scripts/worker-return.py` の verdict `binding_changed`（FR2）
- compare を実行するすべての箇所（create-spec の直接実行、design / create-plan / rework の `worker-return.py` 経由）での停止前の片付けと run の記録（FR3、FR4）
- 停止点 `git-binding-changed` と reason code `git_binding_changed`（FR5）
- 停止の報告（FR6）と再実行時の再開（FR7）

スコープ外:

- git binding 検査そのものを緩めること
- loop-develop 側の再投入（別タスク）
- 外部サービス（Notion）への書き戻し。em-workflow は構造化結果の detail と resume_conditions を出すところまでを担う（A-1）

## 2. ビジネス要件

### 2.1 ビジネス目標

- ディスパッチ中の共有 git 設定の変化による停止を、専用の停止理由で識別できるようにする。
- 停止した run を、再実行だけで再開できる状態で残す。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow の利用者 | develop を interactive または batch で実行する人 |
| loop-develop | batch の構造化結果を読み、停止理由を機械的に識別する consumer |

### 2.3 期待される効果

- 停止理由が `unmapped_stop` ではなく `git_binding_changed` として識別できる。
- 停止時に片付けが済んでおり、feature 名を指定した develop の再実行で再開できる。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | ディスパッチ中に共有の git 設定が変わった run を専用の停止理由で止める | オーケストレーター | 高 |
| UC02 | 停止した run を再実行で再開する | em-workflow の利用者 / loop-develop | 高 |

### 3.2 ユースケース詳細

#### UC01: ディスパッチ中に共有の git 設定が変わった run を専用の停止理由で止める

**アクター**: オーケストレーター

**事前条件**:
- サブエージェントのディスパッチ前に scope snapshot を取っている。
- ディスパッチ中に、並列で動く別の操作で git 設定ファイルの中身だけが変わった。

**基本フロー**:
1. compare が exit 0 / 1 で `binding_changed: true` を出す（FR1）。
2. `worker-return.py` 経由の箇所では、verdict `binding_changed` が返る（FR2）。
3. オーケストレーターは結果を採用せず、violations と rollback のすべての項目を既存の除去手順で除去する（FR3 (1)）。
4. run の `worker_runs` エントリを failed、`active_request_id` を null にして、1 回の `commit-docs.sh` でコミットする（FR3 (2)）。
5. 停止点 `git-binding-changed` で止まり、報告を出す。batch では構造化結果も出す（FR5、FR6）。

**代替フロー**:
- 除去手順が自分の中断条件で止まったときは、既存の中断処理に従い、専用の停止点は使わない（FR4）。
- `commit-docs.sh` が exit 4 になったときは、既存の exit-4 リカバリと docs-commit-conflict の扱いに従う（FR4）。
- FR1 の条件に当たらない git_binding の差は、従来どおり compare が exit 2 になる（NFR1）。

**事後条件**:
- run の `worker_runs` エントリが failed、`active_request_id` が null でコミットされている。
- `workflow.yaml` の step status と phase-state の最上位 status は変わっていない。

#### UC02: 停止した run を再実行で再開する

**アクター**: em-workflow の利用者 / loop-develop

**事前条件**:
- UC01 の停止が済んでいる。

**基本フロー**:
1. feature 名を指定して develop を再実行する。
2. next-action がその step に `run_step` を返す。
3. フェーズは Reconcile on entry で `phase-state.md` の Resume decision table に従い、artifact の有無に応じた dispatching の行を選ぶ。
4. 新しい request_id で dispatch し、新しい snapshot から比べ直す。

**代替フロー**:
- なし

**事後条件**:
- フェーズが新しい request_id で再 dispatch されている。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | compare の binding_changed 判定 | git 設定ファイルの中身だけの変化を exit 2 にせず、`binding_changed: true` を出す | 高 |
| FR2 | worker-return.py の専用 verdict | `binding_changed` が true のとき verdict `binding_changed` を返して止まる | 高 |
| FR3 | 停止前の片付けと run の記録 | change set を除去し、run を failed にしてコミットしてから専用の停止点で止める | 高 |
| FR4 | 既存の中断条件との関係 | 除去手順や commit-docs.sh が止まったときは既存の処理に従う | 高 |
| FR5 | 専用の停止点と reason code | 停止点 `git-binding-changed`、reason code `git_binding_changed` を加える | 高 |
| FR6 | 停止の報告 | 原因と再実行で再開できることを報告と構造化結果に書く | 高 |
| FR7 | 再実行時の再開 | 再実行で Resume decision table に従って再 dispatch する | 高 |

### 4.2 機能詳細

#### FR1: compare の binding_changed 判定

**説明**: `scripts/scope-verify.py` compare は、snapshot の git_binding と現在の状態の差が「両時点に存在する git 設定ファイルの中身の変化」だけで、かつ有効な `core.ignorecase` の値が snapshot 時と同じときは exit 2 にしない。通常どおり change set・violations・rollback を計算し、exit 0 / 1 で stdout に `binding_changed: true` を出す。

**入力**:
- snapshot: object - git_binding と、判定に必要な値（`core.ignorecase` の値、どの制御ファイルが設定ファイルか）を記録したもの
- 現在の worktree と git の状態

**出力**:
- exit code: 0 / 1 / 2
- stdout（exit 0 / 1 のとき）: change set・violations・rollback と `binding_changed`（boolean）

**ビジネスルール**:
- git 設定ファイルとは、git が有効な設定の origin として報告するファイルと、common / per-worktree の config ファイルを指す。info/exclude・info/attributes・global の excludes / attributes ファイルは含まない。
- 差が無いときの exit 0 / 1 の出力は `binding_changed: false` を持つ。
- 上記以外の git_binding の差は従来どおり exit 2 にする。対象は .git の種別や gitfile の中身・git_dir・common_dir・制御ファイルの集合・設定ファイル以外の制御ファイルの状態・hooks_dir・hooks・replace_refs の変化と、設定ファイルの出現・消失。
- `core.ignorecase` の値の変化、HEAD が指す参照の変化、snapshot digest の不一致も従来どおり exit 2 にする。
- 判定に必要な値（`core.ignorecase` の値、どの制御ファイルが設定ファイルか）は snapshot が記録する。

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| git binding の変化 | FR1 の条件に当たらない git_binding の差 | exit 2（従来どおり） |
| core.ignorecase の変化 | 有効な `core.ignorecase` の値が snapshot 時と異なる | exit 2（従来どおり） |
| HEAD 参照の変化 | HEAD が指す参照が変わった | exit 2（従来どおり） |
| snapshot digest の不一致 | snapshot digest が一致しない | exit 2（従来どおり） |

#### FR2: worker-return.py の専用 verdict

**説明**: `scripts/worker-return.py` の step 2 は compare の `binding_changed` を読む。

**入力**:
- compare の出力: object - `binding_changed` を含む

**出力**:
- verdict: `binding_changed`
- violations / rollback: compare が返したまま
- self_write_set: null
- phase_state_write: null
- stale_reasons: 空

**ビジネスルール**:
- `binding_changed` が true のときは、head_moved（stale）と violations（scope_violation）の判定より先に、verdict `binding_changed` を返して止まる。
- step 3 以降は実行しない。

**バリデーション**:

| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| binding_changed | メンバーが存在し、boolean であること | step failure（exit 2） |

**エラーケース**:

| エラー | 条件 | 対応 |
|--------|------|------|
| binding_changed の欠落 | compare の出力にメンバーが無い | step failure（exit 2） |
| binding_changed の型不正 | boolean でない | step failure（exit 2） |

#### FR3: 停止前の片付けと run の記録

**説明**: compare を実行するすべての箇所（create-spec の直接実行、design / create-plan / rework の `worker-return.py` 経由）で、`binding_changed` が true の結果、または verdict `binding_changed` の結果は採用しない。

**処理フロー**:
```mermaid
flowchart TD
    A[binding_changed: true / verdict binding_changed] --> B[violations と rollback のすべての項目を既存の除去手順で除去]
    B --> C{除去手順の中断条件}
    C -->|当たる| D[既存の中断処理に従う]
    C -->|当たらない| E[worker_runs を failed、active_request_id を null にする]
    E --> F[1 回の commit-docs.sh でコミット]
    F --> G{exit 4}
    G -->|Yes| H[既存の exit-4 リカバリと docs-commit-conflict の扱い]
    G -->|No| I[停止点 git-binding-changed で停止]
```

**ビジネスルール**:
- (1) violations と rollback のすべての項目を、`create-spec-phase.md` の Scope verification の既存の除去手順（removal ごとの処理、path quoting rule、parent check、gio）で除去する。
- (2) run の `worker_runs` エントリを dispatched から failed にし、`active_request_id` を null に戻して、1 回の `commit-docs.sh` でコミットする。
- (3) 専用の停止点で run を止める。
- phase-state の最上位の status、`stale_redispatch_count`、`workflow.yaml` は変えない。
- 各 step はフェーズ開始時の status のままになる。create-plan は pending / needs_update、in_progress に更新済みの step は in_progress のままになる。
- stale handling と再 dispatch は行わない。
- `phase-state.md` の `worker_runs[].status` の遷移表と active_request_id lifecycle にこの契機を加える。

#### FR4: 既存の中断条件との関係

**説明**: FR3 (1) の除去手順が自分の中断条件で止まったときは、その既存の中断処理に従い、専用の停止点は使わない。

**ビジネスルール**:
- 中断条件は、retain / unstage の項目があるとき、path quoting rule や parent check に失敗したとき、gio が使えないときを指す。
- FR3 (2) の `commit-docs.sh` が exit 4 になったときは、既存の exit-4 リカバリと docs-commit-conflict の扱いに従う。

#### FR5: 専用の停止点と reason code

**説明**: 停止点 `git-binding-changed` と reason code `git_binding_changed` を加える。

**ビジネスルール**:
- `references/batch-terminal-line.md` の Stop point coverage 表に、停止点 `git-binding-changed`、reason code `git_binding_changed`、Source `references/phases/create-spec-phase.md` の行を加える。
- `scripts/emit-batch-result.py` の `STOP_REASONS` にも同じ対を加え、state は `stopped`、reason は `git_binding_changed` を出す。
- stop_point の語彙と個数の記述（14 の停止点、19 の値）を合わせて更新する。
- step は `## Field values` の一般規則に従い、そのターンで実行した step にする。

#### FR6: 停止の報告

**説明**: 停止時の報告は interactive と batch の両方で出す。

**出力**:
- detail（batch のみ）: 停止箇所（フェーズと worker run の request_id）、原因（ディスパッチ中に git 設定ファイルの中身が変わった）、その run の未採用の出力を除去して run を failed として記録したこと
- resume_conditions（batch のみ）: 「AI がやれる」のラベルを付けた手順。手順は、feature 名を指定して develop を再実行すれば再開できること

#### FR7: 再実行時の再開

**説明**: FR3 の停止の後に feature 名を指定して develop を再実行すると、next-action はその step に `run_step` を返す。

**ビジネスルール**:
- フェーズは Reconcile on entry で `phase-state.md` の Resume decision table に従い、artifact の有無に応じた dispatching の行を選ぶ。
- 新しい request_id で dispatch し、新しい snapshot から比べ直す。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 該当なし

### 5.2 セキュリティ要件
- NFR1 fail-closed の維持: FR1 の条件に当たらない git_binding の差と HEAD 参照の変化は、変更前と同じく exit 2 で止まり、結果を採用しない。
- NFR2 採用しないことの保証: `binding_changed` の結果からは、artifact の記録、self_write_set の記録、workflow patch の適用、step status の更新を一切行わない。
- NFR3 スクリプトの読み取り専用性: `scope-verify.py` と `worker-return.py` は、変更後も worktree・index・git 設定を変更しない。git 設定の変化は元に戻さない。

### 5.3 可用性要件
- 該当なし

### 5.4 保守性要件
- NFR4 テスト: TDD で進め、`python3 test/run-tests.py` がすべて通る。

### 5.5 互換性要件
- 外部の consumer が読む閉じた reason code の集合に値を加える機能追加として、em-workflow の version の minor を上げる（plugin.json と marketplace.json の 2 箇所）（A-11）。
- compare は exit 0 / 1 を保ち、`binding_changed: true` を change set と一緒に stdout で返す。専用の終了コードは使わない（A-2）。

## 6. UI/UX要件

該当なし（UI や視覚的な成果物が無く、スクリプトと参照文書だけの変更のため、design step は skipped）。

## 7. データ要件

### 7.1 データモデル概要

該当なし（データベースは扱わない）。

### 7.2 データ項目

| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| compare の stdout（exit 0 / 1） | binding_changed | boolean | ○ | FR1 の条件に当たる差があれば true、差が無ければ false |
| snapshot | core.ignorecase の値 | - | ○ | FR1 の判定に使う |
| snapshot | 設定ファイルの区別 | - | ○ | どの制御ファイルが git 設定ファイルか |
| worker-return.py の結果 | verdict | string | ○ | 新しい値 `binding_changed` |
| phase-state | worker_runs[].status | string | ○ | dispatched から failed への遷移に FR3 の契機を加える |
| phase-state | active_request_id | string / null | ○ | FR3 の契機で null に戻す |
| batch の構造化結果 | reason | string | ○ | `git_binding_changed` |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

### 8.1 連携システム

| システム名 | 連携方法 | データ |
|------------|----------|--------|
| loop-develop | batch の構造化結果（`emit-batch-result.py` の出力）を読む | state `stopped`、reason `git_binding_changed`、detail、resume_conditions |

### 8.2 API仕様要件

- 外部サービス（Notion）への書き戻しは consumer の役割で、このリポジトリでは検証しない（A-1）。

## 9. 制約条件

### 9.1 技術的制約
- `scope-verify.py` と `worker-return.py` は worktree・index・git 設定を変更しない（NFR3）。
- 除去手順は `create-spec-phase.md` の Scope verification の既存の手順を使う（FR3）。

### 9.2 ビジネス上の制約
- git binding 検査そのものを緩めない。
- loop-develop 側の再投入は別タスクとする。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/git-binding-change-stop/**`
- `test-docs/git-binding-change-stop/**`

`feature-docs/git-binding-change-stop/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/git-binding-change-stop/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/git-binding-change-stop/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/git-binding-change-stop/` ディレクトリを生成しないが、宣言された `test-docs/git-binding-change-stop/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 除去手順が中断条件で止まる | 中 | 既存の中断処理に従い、専用の停止点は使わない（FR4、A-8） |
| commit-docs.sh が exit 4 になる | 中 | 既存の exit-4 リカバリと docs-commit-conflict の扱いに従う（FR4） |

### 10.2 ビジネスリスク

| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| 該当なし | - | - | - |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: ディスパッチ中に git 設定ファイルの中身だけが変わった（例: upstream 設定の追加や branch 節の削除）とき、compare は exit 0 / 1 で `binding_changed: true` を出す。`worker-return.py` は verdict `binding_changed` を返す。run は停止点 `git-binding-changed`（reason `git_binding_changed`）で止まる。（FR1、FR2、FR5）
- [ ] AC-2: 停止前に change set のすべての path が既存の除去手順で除去される。run の `worker_runs` エントリが failed、`active_request_id` が null になり、1 回の `commit-docs.sh` でコミットされる。`workflow.yaml` の step status と phase-state の最上位 status は変わらない。（FR3、FR4）
- [ ] AC-3: 停止時の報告と batch の detail に原因が書かれる。resume_conditions に「AI がやれる」のラベル付きで、feature 名を指定した develop の再実行で再開できることが書かれる。（FR6）
- [ ] AC-4: `emit-batch-result.py` の出力の reason 行が `git_binding_changed` になり、Stop point coverage 表の行と一致する。（FR5）
- [ ] AC-5: hooks・hooks_dir・exclude / attributes ファイル・replace_refs・.git の束縛・設定ファイルの出現や消失・`core.ignorecase` の変化・HEAD 参照の変化は、従来どおり exit 2 になる。（FR1、NFR1）
- [ ] AC-6: 停止後の再実行で、Resume decision table の行に従ってフェーズが新しい request_id で再 dispatch される。（FR7）

### 11.2 KPI

| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| テストの合否 | すべて通る | `python3 test/run-tests.py` |

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1 一時 git リポジトリ（linked worktree）で snapshot を取り、common の config に branch 節を追加してから compare を実行する。exit 0 で `binding_changed: true` になり、change_set と rollback が通常どおり出る。
- [ ] 正常系: TS-2 snapshot の後に config から branch 節を削除し、同時に worker 相当の未追跡ファイルを作る。exit 1 または 0 で `binding_changed: true` になり、そのファイルが violations か rollback に removal untracked で出る。
- [ ] 異常系: TS-3 hook の追加、hook の実行ビットの変化、`core.hooksPath` の設定、info/exclude の変更、replace ref の追加、include で設定ファイルを増やす、`core.ignorecase` の切り替え、HEAD の参照の切り替えのそれぞれで、compare が exit 2 になり stdout が空になる。
- [ ] 正常系: TS-4 差が無いときの compare の exit 0 / 1 の出力が `binding_changed: false` を持つ。
- [ ] 正常系: TS-5 `worker-return.py` に `binding_changed: true` の compare 出力を与える（head_moved true や violations ありとの組み合わせを含む）。verdict が `binding_changed` になり、violations / rollback がそのまま返り、self_write_set と phase_state_write が null で、step 3 以降が実行されない。
- [ ] 異常系: TS-6 compare の出力に `binding_changed` が無い、または boolean でないとき、`worker-return.py` が exit 2 になる。
- [ ] 正常系: TS-7 `emit-batch-result.py` に stop_point `git-binding-changed` を与えると、state `stopped`、reason `git_binding_changed` になる。Stop point coverage 表の行数・reason code の集合・順序を固定しているテストが新しい表と一致する。
- [ ] 正常系: TS-8 `create-spec-phase.md`・`create-plan-phase.md`・develop SKILL.md の design step・`phase-state.md` が `binding_changed` の扱いを FR3 / FR4 のとおりに記述していることを文書テストで確かめる。
- [ ] 境界値: 該当なし
- [ ] セキュリティ: TS-3（fail-closed の維持）
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| git 設定ファイル | git が有効な設定の origin として報告するファイルと、common / per-worktree の config ファイル。info/exclude・info/attributes・global の excludes / attributes ファイルは含まない |
| binding_changed | compare の stdout のメンバー、および `worker-return.py` の verdict。FR1 の条件に当たる git 設定ファイルの中身の変化を示す |
| 停止点 git-binding-changed | この機能で加える専用の停止点。reason code は `git_binding_changed` |
| change set | compare が計算する、ディスパッチ中の変更の集合（violations と rollback） |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A-1: em-workflow は構造化結果の detail と resume_conditions を出すところまでを担う。外部サービス（Notion）への書き戻しは consumer の役割で、このリポジトリでは検証しない。
- [x] A-2: compare は exit 0 / 1 を保ち、`binding_changed: true` を change set と一緒に stdout で返す。専用の終了コードは使わない。
- [x] A-3: 専用の停止の対象は、git 設定ファイルの中身の変化だけで `core.ignorecase` の値が変わらない場合に限る。それ以外の git_binding の差は exit 2 のままにする。
- [x] A-4: 片付けは compare の change set（violations と rollback）全体を既存の除去手順で戻し、run を failed、`active_request_id` を null にしてコミットする。
- [x] A-5: `workflow.yaml` の各 step はフェーズ開始時の status を保つ（create-plan は in_progress を経ない）。再実行時の再開経路は `phase-state.md` の Resume decision table のうち artifact の有無で決まる行に従う。
- [x] A-6: phase-state の最上位 status は failed にしない。Resume decision table に failed の行が無いため。
- [x] A-7: `binding_changed` は head_moved と scope_violation より先に判定する。
- [x] A-8: 除去手順が自分の中断条件（retain / unstage、quoting、parent check、gio 不在）で止まった場合は、専用の停止点を使わず既存の中断処理に従う。
- [x] A-9: 停止点名は `git-binding-changed`、reason code は `git_binding_changed` とする。
- [x] A-10: 片付けと停止の報告は interactive でも同じに行い、構造化結果は batch だけで出す。
- [x] A-11: 外部の consumer が読む閉じた reason code の集合に値を加える機能追加として、em-workflow の version の minor を上げる（plugin.json と marketplace.json の 2 箇所）。

### 14.2 未確認・保留事項
- なし

## 15. 参考資料

- `em-workflow/scripts/scope-verify.py`
- `em-workflow/scripts/worker-return.py`
- `em-workflow/scripts/emit-batch-result.py`
- `em-workflow/references/batch-terminal-line.md`
- `em-workflow/references/phases/create-spec-phase.md`
- `em-workflow/references/phases/create-plan-phase.md`
- `em-workflow/references/phase-state.md`
