# Feature: orchestrator-stay-at-root

## Overview

develop のオーケストレーターの作業ディレクトリをプロジェクトのルートに保つ規定を文書に定め、起動ガードの案内文とテストを合わせて変更する。要件の詳細は `feature-docs/orchestrator-stay-at-root/REQUIREMENTS.md` を参照する。

## Objectives

- develop のオーケストレーターが作業ディレクトリをプロジェクトのルートに保ち、implementer を起動できずに停止しないようにする。

## Technical Requirements

### Functional Requirements

- **FR1:** worktree へ cd しない規定 — develop の SKILL.md は、オーケストレーターが状態確認・文書の読み取り・git 操作のために worktree の中へ cd しないことを求める。git 操作は `git -C <worktree>`、ファイル操作は絶対パスで行う。例外は承認済みコマンドの実行だけとする。
- **FR2:** implementer の起動位置 — implement-phase.md の起動手順は、プロジェクトのルートからの起動を求める規定を保つ。作業ディレクトリが worktree の中にあるときは、単独の cd でルートへ戻ってから起動すると定める。元のリポジトリのルートへ cd しないよう求める Claude Code の指示が出ていても、この復帰を優先すると定める。
- **FR3:** 承認済みコマンド実行後のルートへの復帰 — オーケストレーターは、承認済みコマンドを worktree で実行するとき、単独の cd で移動してから実行する。実行後は、コマンドが成功したか、失敗したか、拒否されたかにかかわらず、直後の Bash 呼び出しの単独の cd でプロジェクトのルートへ戻る。元のリポジトリのルートへ cd しないよう求める Claude Code の指示が出ていても、この復帰を優先する。command-execution-protocol.md の Verbatim execution rule と、develop の SKILL.md の verify の規定が、この同じ手順を示す。
- **FR4:** 起動ガードの案内文 — queue_launch_guard.py が作業ディレクトリを理由に起動を拒否するとき、additionalContext は、単独の cd でルートへ戻る今の案内に加えて、元のリポジトリのルートへ cd しないよう求める Claude Code の指示よりこの復帰を優先することを伝える。
- **FR5:** 再発を検出するテスト — FR1 から FR3 の規定が文書から消えたときに失敗する文書テストと、FR4 の案内文が消えたときに失敗する hook のサブプロセステストを tests/ に置く。

### Non-Functional Requirements

- **NFR1 - 一字一句そのままの実行を保つ:** 承認済みコマンドを一字一句そのまま実行する規定、オーケストレーターの cd 前置の禁止、環境変数の前置の禁止、文字列の分割・結合・引用の禁止を弱めない。bash_guard.py の判定は変えない。
- **NFR2 - 起動ガードの拒否条件と journal の動作を保つ:** queue_launch_guard.py の拒否条件と、journal への記録の動作を変えない。変えるのは、作業ディレクトリを理由に拒否したときの additionalContext だけとする。
- **NFR3 - 起動ガードの内容固定値の更新:** tests/test_merge_unverified_exit_doc_contract.py の `EXPECTED_LAUNCH_GUARD_SHA256` と直上のコメントを、queue_launch_guard.py の変更と同じコミットで更新する。コメントが示すタスク名を確かめるテストも、同じコミットで揃える。
- **NFR4 - ターンを終える条件の項目を変えない:** develop の SKILL.md の、ターンを終える条件の番号付き項目 1 から 8 を変えない。この範囲は tests/test_nonterminal_result_develop_skill.py が sha256 で固定している。
- **NFR5 - テストの依存:** テストは Python 標準ライブラリの unittest だけで書き、tests/ に test_*.py として置く。

## Implementation Approach

### 変更箇所

| 対象 | 変更内容 | 要件 |
|------|----------|------|
| develop の SKILL.md | worktree の中へ cd しない規定 | FR1 |
| develop の SKILL.md の verify の規定 | 承認済みコマンド実行後の復帰と優先関係 | FR3 |
| implement-phase.md の起動手順（Step I.2.a） | 単独の cd での復帰と優先関係 | FR2 |
| command-execution-protocol.md の Verbatim execution rule | 承認済みコマンド実行後の復帰と優先関係 | FR3 |
| queue_launch_guard.py | 作業ディレクトリを理由に拒否したときの additionalContext | FR4, NFR2 |
| tests/test_merge_unverified_exit_doc_contract.py | `EXPECTED_LAUNCH_GUARD_SHA256`、直上のコメント、コメントのタスク名を確かめるテスト | NFR3 |
| tests/ の test_*.py | 文書テストと hook のサブプロセステスト | FR5, NFR5 |

### 変更しない箇所

| 対象 | 要件 |
|------|------|
| bash_guard.py の判定 | NFR1 |
| queue_launch_guard.py の拒否条件と journal への記録の動作 | NFR2 |
| develop の SKILL.md の、ターンを終える条件の番号付き項目 1 から 8 | NFR4 |

## Assumptions

- **A1:** worktree へ cd しない規定は develop の走行全体に適用する。例外は承認済みコマンドの実行だけとする。
- **A2:** オーケストレーターの worktree への cd を機械的に拒否する hook は追加しない。
- **A3:** 起動ガードの拒否条件と、承認済みコマンドを一字一句そのまま実行する規定は変えない。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths:

- `feature-docs/orchestrator-stay-at-root/**`
- `test-docs/orchestrator-stay-at-root/**`

`feature-docs/orchestrator-stay-at-root/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/orchestrator-stay-at-root/**` covers
`test-docs/orchestrator-stay-at-root/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/orchestrator-stay-at-root/` directory at all; the declared
`test-docs/orchestrator-stay-at-root/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### 規定の文書テスト

- [ ] TS-1 (FR1, FR5 / AC1, AC5): develop の SKILL.md を読み、worktree の中へ cd しない規定、`git -C` と絶対パスを使う規定、承認済みコマンドの実行だけを例外とする規定があることを確かめる。規定を取り除いた本文では同じ検査が失敗することも確かめる。
- [ ] TS-2 (FR2, FR5 / AC2, AC5): implement-phase.md の Step I.2.a を読み、ルートからの起動、単独の cd での復帰、Claude Code の指示に対する優先関係があることを確かめる。優先関係を取り除いた本文では同じ検査が失敗することも確かめる。
- [ ] TS-3 (FR3, FR5 / AC3, AC5): command-execution-protocol.md の Verbatim execution rule を読み、オーケストレーターの項目に、成功・失敗・拒否にかかわらず直後の Bash 呼び出しの単独の cd でルートへ戻る規定と優先関係があることを確かめる。どちらかを取り除いた本文では同じ検査が失敗することも確かめる。
- [ ] TS-4 (FR3, FR5 / AC3, AC5): develop の SKILL.md の verify フェーズの節を読み、TS-3 と同じ復帰の規定と優先関係があることを確かめる。どちらかを取り除いた本文では同じ検査が失敗することも確かめる。

### hook のサブプロセステスト

- [ ] TS-5 (FR4, FR5, NFR2 / AC4, AC5, AC7): 作業ディレクトリを integration worktree にした implementer の起動を queue_launch_guard.py に渡す。判定が deny であること、additionalContext にルートのパス・単独の cd の案内・優先関係が含まれること、journal にイベントが無いことを確かめる。
- [ ] TS-6 (NFR2 / AC7): 作業ディレクトリをプロジェクトのルートと、その下のディレクトリにした起動を queue_launch_guard.py に渡す。どちらも出力が無く、journal に launched が記録されることを確かめる（既存の TestCwdOutsideProjectRoot）。

### 既存の規定と固定値の確認

- [ ] TS-7 (NFR1 / AC6): tests/test_cd_prefix_exception_docs.py を実行し、一字一句そのままの実行、cd 前置の禁止、環境変数の前置の禁止、分割・結合・引用の禁止の規定が残っていることを確かめる。
- [ ] TS-8 (NFR3 / AC8): tests/test_merge_unverified_exit_doc_contract.py を実行し、queue_launch_guard.py の固定値と直上のコメントが変更後の内容に合っていることを確かめる。
- [ ] TS-9 (NFR4 / AC9): tests/test_nonterminal_result_develop_skill.py を実行し、ターンを終える条件の番号付き項目 1 から 8 が変わっていないことを確かめる。
- [ ] TS-10 (NFR5 / AC10): 追加したテストの import が標準ライブラリだけであることを確かめ、`python3 -m unittest discover -s tests` を実行して全件が通ることを確かめる。

## Success Criteria

- [ ] AC1 (FR1): develop の SKILL.md に、状態確認・文書の読み取り・git 操作のために worktree の中へ cd しないこと、`git -C` と絶対パスを使うこと、例外が承認済みコマンドの実行だけであることが書かれている。
- [ ] AC2 (FR2): implement-phase.md の起動手順に、プロジェクトのルートから起動すること、作業ディレクトリが worktree の中にあるときは単独の cd で戻ること、Claude Code の指示よりこの復帰を優先することが書かれている。
- [ ] AC3 (FR3): command-execution-protocol.md の Verbatim execution rule と develop の SKILL.md の verify の規定の両方に、成功・失敗・拒否にかかわらず直後の Bash 呼び出しの単独の cd でルートへ戻ることと、Claude Code の指示よりこの復帰を優先することが書かれている。
- [ ] AC4 (FR4): 作業ディレクトリが integration worktree にある implementer の起動は拒否され、additionalContext にプロジェクトのルートのパス、単独の cd で戻る案内、Claude Code の指示よりこの復帰を優先することが含まれる。
- [ ] AC5 (FR5): AC1 から AC3 の規定のどれかを文書から取り除くと文書テストが失敗し、AC4 の優先関係を案内文から取り除くと hook のテストが失敗する。
- [ ] AC6 (NFR1): tests/test_cd_prefix_exception_docs.py の既存のテストが通り、bash_guard.py に変更が無い。
- [ ] AC7 (NFR2): tests/test_queue_launch_guard.py の既存のテストが通る。作業ディレクトリを理由に拒否した起動は journal にイベントを残さず、ルートまたはその下のディレクトリからの起動は許可されて launched を 1 件記録する。
- [ ] AC8 (NFR3): `EXPECTED_LAUNCH_GUARD_SHA256` が変更後の queue_launch_guard.py の sha256 と一致し、直上のコメントがその値を設定したタスクを示している。
- [ ] AC9 (NFR4): tests/test_nonterminal_result_develop_skill.py が、固定値を変えずに通る。
- [ ] AC10 (NFR5): 追加したテストが標準ライブラリだけを import し、`python3 -m unittest discover -s tests` が通る。

## Open Questions

なし

## References

- 要件定義書: `feature-docs/orchestrator-stay-at-root/REQUIREMENTS.md`
