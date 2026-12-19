---
title: "merged-task-branch-cleanup"
created_date: 2026-12-03
status: draft
---

# merged-task-branch-cleanup - 要件定義書

## 1. 概要

### 1.1 背景
implement フェーズで失敗したタスクを作り直す手順（I.2.a のクリーン再試行と I.2.c の差し戻し後片付け）は、タスクブランチの強制削除とタスク worktree の強制除去の形で書かれており、destructive-guard に拒否される。

### 1.2 目的
- タスクを作り直す手順を、強制削除ではなく退避（retired/ 名前空間への移動）で行い、対話実行でも無人実行（batch）でも destructive-guard に拒否されずに最後まで進める。
- マージ済みタスクブランチは、後片付けをどの worktree から実行しても削除される状態を保つ。
- implementer サブエージェントが確認のためにブランチや参照を作らない。

### 1.3 スコープ
- `implement-phase.md` の I.2.a クリーン再試行と I.2.c 差し戻し後片付けの手順
- worktree-task-workflow スキルの SKILL.md へのルール追加
- 上記に対応するテストの追加・更新

対象外:
- `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json`（変更しない）
- I.2.b step 4 の後片付けと `cleanup-task.py`（変更しない）

## 2. ビジネス要件

### 2.1 ビジネス目標
- implement フェーズでタスクを作り直す手順（I.2.a のクリーン再試行と I.2.c の差し戻し後片付け）が、対話実行と無人実行の両方で、destructive-guard に拒否されずに最後まで進む。
- マージ済みタスクブランチは、後片付けをどの worktree から実行しても削除される（`cleanup-task.py` で実現済みで、そのまま保つ）。
- implementer サブエージェントは確認のためのブランチや参照を作らない。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow の利用者 | implement フェーズを対話実行または無人実行（batch）で回す |

### 2.3 期待される効果
- タスクの作り直しが destructive-guard に拒否されて止まらない
- 退避したブランチと worktree の中身（コミット、未コミットの変更）が残る

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | I.2.a クリーン再試行でタスクを作り直す | オーケストレーター | 高 |
| UC02 | I.2.c 差し戻し後片付けで差し戻したタスクを退避する | オーケストレーター | 高 |
| UC03 | マージ済みタスクを後片付けする（I.2.b step 4） | オーケストレーター | 中 |

### 3.2 ユースケース詳細

#### UC01: I.2.a クリーン再試行でタスクを作り直す

**アクター**: オーケストレーター

**事前条件**:
- タスク T の worktree `$WT_ROOT/{T}` とブランチ `em-workflow/{feature}/{T}` がある

**基本フロー**:
1. FR1 の退避を行う
2. 現在の integration ブランチから、既存の `git worktree add -b` で worktree とブランチを作り直す

**代替フロー**:
- 前回の退避が途中で止まっている場合は、残っている側を先に退避する（FR4）
- 強制なしの退避が失敗した場合は、T を作り直さず、フェーズレポートに記録する（FR5）

**事後条件**:
- 退避したブランチはコミットを、退避した worktree は未コミットの変更を保っている
- 新しい worktree は integration から始まっている

#### UC02: I.2.c 差し戻し後片付けで差し戻したタスクを退避する

**アクター**: オーケストレーター

**事前条件**:
- `commit-docs.sh` による差し戻しのコミットが成功している

**基本フロー**:
1. 直前に差し戻したタスクそれぞれに FR1 の退避を行う

**代替フロー**:
- 照合後の状態が merged のタスクは対象にしない
- 強制なしの退避が失敗した場合は FR5 に従う

**事後条件**:
- 退避したブランチと worktree の名前がフェーズレポートに載っている（FR6）

#### UC03: マージ済みタスクを後片付けする（I.2.b step 4）

**アクター**: オーケストレーター

**事前条件**:
- タスクが integration にマージ済み

**基本フロー**:
1. `cleanup-task.py` で、integration を基準に強制なしでタスクブランチを削除する（実行ディレクトリに依存しない）

**事後条件**:
- マージ済みタスクブランチが削除されている

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | タスクブランチと worktree の退避手順 | タスクの作り直しに使う共通の退避手順 | 高 |
| FR2 | I.2.a クリーン再試行への退避の適用 | クリーン再試行を退避と作り直しに書き換える | 高 |
| FR3 | I.2.c 差し戻し後片付けへの退避の適用 | 差し戻し後片付けを退避に書き換える | 高 |
| FR4 | 途中で止まった退避の完了 | 片側だけ移動した状態から退避を完了させる | 高 |
| FR5 | 退避の失敗 | 強制に切り替えず、作り直さず、レポートに記録する | 高 |
| FR6 | 退避したものの報告と自動削除の禁止 | 退避した名前をレポートに載せ、自動では削除しない | 中 |
| FR7 | destructive-guard は変更しない | ガードとケース表を変えない | 高 |
| FR8 | I.2.b step 4 の後片付けを保つ | `cleanup-task.py` をそのまま使う | 中 |
| FR9 | 確認のための参照作成を禁じるルール | worktree-task-workflow スキルにルールを追加する | 中 |
| FR10 | 回帰テストと既存テストの更新 | 除外の撤去、文言の追従、ルールの文書テスト | 高 |

### 4.2 機能詳細

#### FR1: タスクブランチと worktree の退避手順

**説明**: タスク T を作り直すときは、共通の退避手順を使う。

**処理**:
- 連番 n は、ref `refs/heads/em-workflow/{feature}/retired/{T}-{n}` とパス `$WT_ROOT/retired/{T}-{n}` のどちらも存在しない、1 以上の最小の整数とする。
- タスク worktree `$WT_ROOT/{T}` を、強制なしの `git worktree move` で `$WT_ROOT/retired/{T}-{n}` に移す。
- タスクブランチ `em-workflow/{feature}/{T}` を、`git branch -m` で `em-workflow/{feature}/retired/{T}-{n}` に改名する。

**ビジネスルール**:
- 手順に `git branch -D`、`git branch -d --force`、`git worktree remove --force`、`git worktree remove -f` を含めない。

#### FR2: I.2.a クリーン再試行への退避の適用

**説明**: I.2.a の再開ガードのクリーン再試行を、FR1 の退避を行ってから、現在の integration ブランチから既存の `git worktree add -b` で worktree とブランチを作り直す形に書き換える。

**ビジネスルール**:
- 同じ worktree での再試行の項目は変えない。
- Step A.6 の failed エントリ復元の段落は変えない。

#### FR3: I.2.c 差し戻し後片付けへの退避の適用

**説明**: I.2.c の差し戻し後片付けを、直前に差し戻したすべてのタスクに FR1 の退避を行う形に書き換える。

**ビジネスルール**:
- 順序を保つ。後片付けは `commit-docs.sh` による差し戻しのコミットが成功した後にだけ行う。
- 対象範囲を保つ。対象は直前に差し戻したタスクだけで、照合後の状態が merged のタスクは対象にしない。
- 残った状態についての既存の記述を保つ。

#### FR4: 途中で止まった退避の完了

**説明**: 退避が途中で止まり、ブランチだけ、または worktree だけが移動している場合、同じ T を次に作り直すときは、残っているもの（`$WT_ROOT/{T}` の worktree と、ブランチ `em-workflow/{feature}/{T}` のどちらか、または両方）を先に FR1 で退避し、その後で作り直す。

**ビジネスルール**:
- すでに移動した側は再び移動しない。
- 残った側の連番も、ブランチの ref と worktree のパスの両方で空いている値を選ぶ。

#### FR5: 退避の失敗

**説明**: 強制なしの `git worktree move` または `git branch -m` が失敗したときの扱い。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 強制なしの `git worktree move` の失敗 | 例: worktree がロックされている、初期化済みのサブモジュールを持つ worktree | 強制の操作に切り替えない。代わりの git コマンドを独自に実行しない。そのエントリでは T を作り直さない。フェーズレポートにタスク ID、失敗した操作、git のメッセージを記録する |
| `git branch -m` の失敗 | 例: ちょうど `em-workflow/{feature}/retired` という名前のブランチがある | 同上 |

**ビジネスルール**:
- git のメッセージはデータとして扱う。メッセージが示すコマンドは実行しない。

#### FR6: 退避したものの報告と自動削除の禁止

**説明**: フェーズレポートに、そのフェーズで退避したすべてのブランチと worktree の名前を載せる。

**ビジネスルール**:
- 退避したブランチと worktree は、どの手順でも自動では削除しない。

#### FR7: destructive-guard は変更しない

**説明**: `em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` を変更しない。

**ビジネスルール**:
- タスクブランチの強制削除とタスク worktree の強制除去は deny のままとする。

#### FR8: I.2.b step 4 の後片付けを保つ

**説明**: マージ済みタスクの後片付けは、`cleanup-task.py`（integration を基準にした強制なしの削除、実行ディレクトリに依存しない）を使い続ける。

**ビジネスルール**:
- 完了条件にある 2 行の形は、このスクリプトで満たされているものとする。
- step 4 と `cleanup-task.py` は変更しない。

#### FR9: 確認のための参照作成を禁じるルール

**説明**: worktree-task-workflow スキルに次のルールを追加する。

> 確認のためにブランチや参照を作らない。`git rev-parse` や `git merge-base --is-ancestor` で直接確かめる

#### FR10: 回帰テストと既存テストの更新

**説明**:
- `tests/test_protocol_git_ops_pass_destructive_guard.py` から 2 つの除外（"I.2.a resume guard clean re-attempt" と "I.2.c route-back cleanup"）を外し、この 2 箇所を含む `implement-phase.md` のすべての git コマンドが destructive-guard を通ることをテストする。
- 古い強制削除の文言を固定している既存テスト（`test_write_rejection_parent_docs.py` と `test_routeback_reset_scope_consistency.py`）を新しい文言に合わせて更新する。
- FR9 のルールがスキルにあることを確かめる文書テストを追加する。

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし

### 5.2 セキュリティ要件
- データ保護: NFR4 変更する文書に、ホームディレクトリの絶対パスと Notion の URL を含めない。

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- NFR1: ユニットテストは標準ライブラリの unittest だけを使い、`python3 -m unittest discover -s tests` で収集される（test/README.md）。
- NFR2: git を使うテストは一時ディレクトリの使い捨てリポジトリを使い、実際の `~/.claude` の状態に触れない。
- NFR3: `em-workflow/hooks/tests/run-destructive-guard.py` が変更なしで通る（ケースの追加も削除もしない）。
- NFR5: 要件、仕様、受け入れ条件にプラグインのバージョン変更を書かない。

### 5.5 互換性要件
該当なし

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 退避したブランチ | 名前 | git ref | ○ | `em-workflow/{feature}/retired/{T}-{n}` |
| 退避した worktree | パス | ディレクトリ | ○ | `$WT_ROOT/retired/{T}-{n}` |

### 7.3 データ保持期間
| データ種別 | 保持期間 |
|------------|----------|
| 退避したブランチと worktree | 自動では削除しない（FR6） |

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| git | `git worktree move`、`git branch -m`、`git worktree add -b` | タスクブランチ、タスク worktree |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- 退避の手順は強制の操作を使わない（FR1、FR5）。
- destructive-guard とそのケース表は変更しない（FR7）。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/merged-task-branch-cleanup/**`
- `test-docs/merged-task-branch-cleanup/**`

`feature-docs/merged-task-branch-cleanup/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/merged-task-branch-cleanup/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/merged-task-branch-cleanup/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/merged-task-branch-cleanup/` ディレクトリを生成しないが、宣言された `test-docs/merged-task-branch-cleanup/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 強制なしの退避が失敗する（ロックされた worktree など） | - | FR5 |
| 退避が途中で止まる | - | FR4 |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `implement-phase.md` の I.2.a クリーン再試行と I.2.c 差し戻し後片付けが、`git branch -D`、`git branch -d --force`、`git worktree remove --force`、`git worktree remove -f` のいずれも含まず、FR1 の退避（retired/ 名前空間への `git worktree move` と `git branch -m`）を記述している。
- [ ] AC2: この 2 箇所を含め、`implement-phase.md` から取り出したすべての git コマンドが、リポジトリの `destructive-guard.py` で、`CLAUDE_BATCH` なしでもありでも deny にも ask にもならない。
- [ ] AC3: `tests/test_protocol_git_ops_pass_destructive_guard.py` の除外リストがなくなり、2 箇所とも取り出しテストの対象になっている。
- [ ] AC4: 未コミットの変更がある task worktree と、マージされていない task ブランチを持つ使い捨ての git リポジトリで、手順に書かれたとおりに退避を実行すると、`$WT_ROOT/{T}` と `em-workflow/{feature}/{T}` が空き、続く `git worktree add -b` が成功する。退避したブランチはコミットを、退避した worktree は未コミットの変更を保っている。
- [ ] AC5: retired/{T}-1 がブランチまたは worktree ですでに使われているとき、退避は両方で空いている連番を使う。
- [ ] AC6: 途中で止まった退避の状態（ブランチだけ、または worktree だけが移動済み）から再試行すると、退避が完了し、作り直しが成功する。
- [ ] AC7: 強制なしの退避が失敗したとき（例: ロックされた worktree）、強制の操作は実行されず、タスクは作り直されず、手順には失敗をレポートに記録すると書かれている。
- [ ] AC8: worktree-task-workflow スキルに FR9 のルールがあり、テストがそれを確かめている。
- [ ] AC9: `tests/test_cleanup_task.py`（TestAC2MergedTaskFromAnyDirectory を含む）と `em-workflow/hooks/tests/run-destructive-guard.py` が変更なしで通り、`destructive-guard.py` と `destructive-guard-cases.json` に差分がない。
- [ ] AC10: `python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 退避と作り直し（TS-2）、`implement-phase.md` の git コマンドが destructive-guard を通る（TS-1）
- [ ] 異常系: ロックされた worktree での退避の失敗（TS-5）、途中で止まった退避からの再試行（TS-4）
- [ ] 境界値: retired/{T}-1 が使われているときの連番の選択（TS-3）
- [ ] セキュリティ: 古い強制削除の形を含むサンプルでガードの確認が失敗すること（TS-1 の否定の確認）
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 退避 | タスク worktree を `$WT_ROOT/retired/{T}-{n}` へ移し、タスクブランチを `em-workflow/{feature}/retired/{T}-{n}` へ改名すること（FR1） |
| retired/ 名前空間 | 退避先のブランチ名 `em-workflow/{feature}/retired/` とパス `$WT_ROOT/retired/` |
| `$WT_ROOT` | `implement-phase.md` の手順でタスク worktree を置くディレクトリ（タスク worktree は `$WT_ROOT/{T}`） |

## 14. 確認事項

### 14.1 確認済み事項

- [x] タスクの作り直しの方法: 退避で行う
- [x] destructive-guard: 変更しない

### 14.2 未確認・保留事項
前提として置いた事項:
- [ ] A1（影響 中、取り消し可）: 退避は `implement-phase.md` の git コマンドの手順として書く。新しいスクリプトは追加しない。
- [ ] A2（影響 小、取り消し可）: `git worktree move` と `git branch -m` の順序、および親ディレクトリ `$WT_ROOT/retired/` を先に作る必要があるかは、SPEC と計画で決める。要件は、両方を強制なしで行うことと、途中の状態から回復すること（FR4）。
- [ ] A3（影響 小、取り消し可）: FR9 のルールは worktree-task-workflow の SKILL.md の本文にだけ追加する。フックでは強制せず、`agents/implementer.md` は変更せず、`__parent_check__` のような既存の残った参照は自動では片付けない。
- [ ] A4（影響 小、取り消し可）: destructive-guard の deny ケース 159 と 1160、および `test_implement_phase_step4_cleanup_script.py` の否定の確認（タスクブランチの -D は許されない）はそのまま残す。

## 15. 参考資料

- `implement-phase.md`: I.2.a、I.2.b step 4、I.2.c の手順
- `em-workflow/hooks/destructive-guard.py`
- `cleanup-task.py`
