---
title: "orchestrator-stay-at-root"
created_date: 2026-12-10
status: draft
---

# orchestrator-stay-at-root - 要件定義書

## 1. 概要

### 1.1 目的

develop のオーケストレーターが作業ディレクトリをプロジェクトのルートに保ち、implementer を起動できずに停止しないようにする。

### 1.2 スコープ

対象:

- develop の SKILL.md の規定（FR1、FR3）
- implement-phase.md の起動手順（FR2）
- command-execution-protocol.md の Verbatim execution rule（FR3）
- queue_launch_guard.py の additionalContext（FR4）
- tests/ のテスト（FR5、NFR3）

対象外:

- オーケストレーターの worktree への cd を機械的に拒否する hook の追加（A2）
- queue_launch_guard.py の拒否条件と journal への記録の動作の変更（NFR2）
- bash_guard.py の判定の変更（NFR1）

## 2. ビジネス要件

### 2.1 ビジネス目標

- develop のオーケストレーターが作業ディレクトリをプロジェクトのルートに保ち、implementer を起動できずに停止しないようにする。

## 3. 機能要件

### 3.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | worktree へ cd しない規定 | 確定 |
| FR2 | implementer の起動位置 | 確定 |
| FR3 | 承認済みコマンド実行後のルートへの復帰 | 確定 |
| FR4 | 起動ガードの案内文 | 確定 |
| FR5 | 再発を検出するテスト | 確定 |

### 3.2 機能詳細

#### FR1: worktree へ cd しない規定

- develop の SKILL.md は、オーケストレーターが状態確認・文書の読み取り・git 操作のために worktree の中へ cd しないことを求める。
- git 操作は `git -C <worktree>`、ファイル操作は絶対パスで行う。
- 例外は承認済みコマンドの実行だけとする。

#### FR2: implementer の起動位置

- implement-phase.md の起動手順は、プロジェクトのルートからの起動を求める規定を保つ。
- 作業ディレクトリが worktree の中にあるときは、単独の cd でルートへ戻ってから起動すると定める。
- 元のリポジトリのルートへ cd しないよう求める Claude Code の指示が出ていても、この復帰を優先すると定める。

#### FR3: 承認済みコマンド実行後のルートへの復帰

- オーケストレーターは、承認済みコマンドを worktree で実行するとき、単独の cd で移動してから実行する。
- 実行後は、コマンドが成功したか、失敗したか、拒否されたかにかかわらず、直後の Bash 呼び出しの単独の cd でプロジェクトのルートへ戻る。
- 元のリポジトリのルートへ cd しないよう求める Claude Code の指示が出ていても、この復帰を優先する。
- command-execution-protocol.md の Verbatim execution rule と、develop の SKILL.md の verify の規定が、この同じ手順を示す。

#### FR4: 起動ガードの案内文

- queue_launch_guard.py が作業ディレクトリを理由に起動を拒否するとき、additionalContext は、単独の cd でルートへ戻る今の案内に加えて、元のリポジトリのルートへ cd しないよう求める Claude Code の指示よりこの復帰を優先することを伝える。

#### FR5: 再発を検出するテスト

- FR1 から FR3 の規定が文書から消えたときに失敗する文書テストを tests/ に置く。
- FR4 の案内文が消えたときに失敗する hook のサブプロセステストを tests/ に置く。

## 4. 非機能要件

### NFR1: 一字一句そのままの実行を保つ

- 承認済みコマンドを一字一句そのまま実行する規定、オーケストレーターの cd 前置の禁止、環境変数の前置の禁止、文字列の分割・結合・引用の禁止を弱めない。
- bash_guard.py の判定は変えない。

### NFR2: 起動ガードの拒否条件と journal の動作を保つ

- queue_launch_guard.py の拒否条件と、journal への記録の動作を変えない。
- 変えるのは、作業ディレクトリを理由に拒否したときの additionalContext だけとする。

### NFR3: 起動ガードの内容固定値の更新

- tests/test_merge_unverified_exit_doc_contract.py の `EXPECTED_LAUNCH_GUARD_SHA256` と直上のコメントを、queue_launch_guard.py の変更と同じコミットで更新する。
- コメントが示すタスク名を確かめるテストも、同じコミットで揃える。

### NFR4: ターンを終える条件の項目を変えない

- develop の SKILL.md の、ターンを終える条件の番号付き項目 1 から 8 を変えない。
- この範囲は tests/test_nonterminal_result_develop_skill.py が sha256 で固定している。

### NFR5: テストの依存

- テストは Python 標準ライブラリの unittest だけで書き、tests/ に test_*.py として置く。

## 5. UI/UX要件

デザインステップは実施しない。変更対象は規定の文書・hook の案内文・テストで、画面や視覚的なデザインを含まない。

## 6. 制約条件

### 6.1 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/orchestrator-stay-at-root/**`
- `test-docs/orchestrator-stay-at-root/**`

`feature-docs/orchestrator-stay-at-root/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/orchestrator-stay-at-root/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/orchestrator-stay-at-root/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/orchestrator-stay-at-root/` ディレクトリを生成しないが、宣言された `test-docs/orchestrator-stay-at-root/**` は依然として正しい。

## 7. 成功基準

### 7.1 受け入れ基準

- [ ] AC1（FR1）: develop の SKILL.md に、状態確認・文書の読み取り・git 操作のために worktree の中へ cd しないこと、`git -C` と絶対パスを使うこと、例外が承認済みコマンドの実行だけであることが書かれている。
- [ ] AC2（FR2）: implement-phase.md の起動手順に、プロジェクトのルートから起動すること、作業ディレクトリが worktree の中にあるときは単独の cd で戻ること、Claude Code の指示よりこの復帰を優先することが書かれている。
- [ ] AC3（FR3）: command-execution-protocol.md の Verbatim execution rule と develop の SKILL.md の verify の規定の両方に、成功・失敗・拒否にかかわらず直後の Bash 呼び出しの単独の cd でルートへ戻ることと、Claude Code の指示よりこの復帰を優先することが書かれている。
- [ ] AC4（FR4）: 作業ディレクトリが integration worktree にある implementer の起動は拒否され、additionalContext にプロジェクトのルートのパス、単独の cd で戻る案内、Claude Code の指示よりこの復帰を優先することが含まれる。
- [ ] AC5（FR5）: AC1 から AC3 の規定のどれかを文書から取り除くと文書テストが失敗し、AC4 の優先関係を案内文から取り除くと hook のテストが失敗する。
- [ ] AC6（NFR1）: tests/test_cd_prefix_exception_docs.py の既存のテストが通り、bash_guard.py に変更が無い。
- [ ] AC7（NFR2）: tests/test_queue_launch_guard.py の既存のテストが通る。作業ディレクトリを理由に拒否した起動は journal にイベントを残さず、ルートまたはその下のディレクトリからの起動は許可されて launched を 1 件記録する。
- [ ] AC8（NFR3）: `EXPECTED_LAUNCH_GUARD_SHA256` が変更後の queue_launch_guard.py の sha256 と一致し、直上のコメントがその値を設定したタスクを示している。
- [ ] AC9（NFR4）: tests/test_nonterminal_result_develop_skill.py が、固定値を変えずに通る。
- [ ] AC10（NFR5）: 追加したテストが標準ライブラリだけを import し、`python3 -m unittest discover -s tests` が通る。

## 8. テストシナリオ

テストシナリオ TS-1 から TS-10 は SPEC.md の Test Scenarios に記載する。

## 9. 確認事項

### 9.1 確認済み事項

batch 実行中の Codex への相談で決めた事項。

- [x] `requirement.approved-command-return`: 単独の cd を維持し、実行の成否にかかわらず直後の Bash 呼び出しの単独の cd でルートへ戻り、Claude Code の指示よりこの復帰を優先する（FR3）。
- [x] `requirement.launch-guard-guidance`: 起動ガードの additionalContext に、Claude Code の指示よりルートへの復帰を優先することを加える。拒否条件は変えない（FR4、NFR2）。

### 9.2 仮定

| ID | 内容 | 影響度 |
|----|------|--------|
| A1 | worktree へ cd しない規定は develop の走行全体に適用する。例外は承認済みコマンドの実行だけとする。 | 低 |
| A2 | オーケストレーターの worktree への cd を機械的に拒否する hook は追加しない。 | 低 |
| A3 | 起動ガードの拒否条件と、承認済みコマンドを一字一句そのまま実行する規定は変えない。 | 高 |

### 9.3 未確認・保留事項

なし
