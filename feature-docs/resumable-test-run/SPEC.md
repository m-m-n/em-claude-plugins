# Feature: resumable-test-run

## Overview

リポジトリの全テストスイートを単位に分けて逐次実行し、各単位の状態を worktree の git dir 直下の使い捨ての記録ファイルに記録するランナー `test/run-tests.py` を追加する。実行が外部から打ち切られたとき（例: `/em-workflow:merge` 中の claude-batch の drain timeout）、同じコマンドの次の起動は最初からやり直さず残りの単位から続け、完了する。要件は `feature-docs/resumable-test-run/REQUIREMENTS.md` を参照。

## Objectives

- リポジトリの全テストスイートを単位に分けて実行し、通過した単位を使い捨ての記録ファイルに記録する。
- 実行が外部から打ち切られたとき、同じコマンドの次の起動が最初からやり直さず残りの単位から続け、完了する。

## User Stories

### US1: 全テストスイートを単位に分けて実行する
test_command の実行者として、`python3 test/run-tests.py` で全テストスイートを単位に分けて実行し、通過した単位を記録したい。

**Acceptance Criteria:**
- [ ] AC-1（FR1, FR2）: テストファイルが 20 を超えるとき、ランナーは 4 単位を順に実行し、各テストファイルをちょうど 1 回ずつ実行する。20 以下のときは 1 単位で実行する。
- [ ] AC-2（FR3）: 実行中、`git rev-parse --git-dir` の下の記録ファイルはテストしたコミット ID と各単位の状態を持ち、実行中の単位は状態 `running` である。
- [ ] AC-8（FR6）: 単位のテストが失敗したとき、ランナーはその単位を分割せず、以降の単位を実行せず、失敗を報告して非 0 で終わる。同じコミットでの次の起動は、それより前の `passed` の単位を飛ばし、その単位を分割せずに再実行する。
- [ ] AC-9（FR7）: すべての単位が通過すると、記録ファイルが削除され、ランナーは終了コード 0 で終わる。

### US2: 打ち切られた実行を残りの単位から続ける
test_command の実行者として、実行が外部から打ち切られたとき、同じコマンドの次の起動で最初からやり直さず残りの単位から続けて完了させたい。

**Acceptance Criteria:**
- [ ] AC-3（FR4）: コミット ID が HEAD と等しい正しい記録があり、追跡ファイルに未コミットの変更がない起動では、`passed` の単位を実行せず、残りの単位だけを実行する。
- [ ] AC-4（FR4）: 記録のコミット ID が HEAD と異なる、または記録がない・読めない起動では、全単位を最初から実行する。
- [ ] AC-5（FR4）: 追跡ファイルに未コミットの変更がある起動では、全単位を最初から実行し、既存の記録を削除し、実行後に記録が残らない。
- [ ] AC-6（FR5）: 前回の起動で状態 `running` のまま残った単位は 2 つに分割され、その前半から実行を続ける。
- [ ] AC-7（FR5）: 状態 `running` のまま残った 1 ファイルの単位は分割しない。ランナーは何も実行せず、そのファイルのパスを出力し、記録を変えずに非 0 で終わる。
- [ ] AC-10（FR4, FR5, FR7）: 実行が外部から打ち切られた後（同じコミットで `passed` の単位と `running` の単位 1 つを持つ記録で模擬する）、次の起動は残りの単位から続け、終了コード 0 で終わる。

### Repository Acceptance Criteria
- [ ] AC-11（FR8）: `test/README.md` が単体テストのコマンドとして `python3 test/run-tests.py` を記載し、`em-workflow/` 配下のファイルは変更されていない。
- [ ] AC-12（FR9, NFR1）: `tests/test_run_tests.py` が再開・分割・コミット ID の不一致・テスト失敗のテストを持ち、それらが `python3 -m unittest discover -s tests` と `python3 test/run-tests.py` の両方で通る。

## Technical Requirements

### Functional Requirements
- **FR1:** ランナーのコマンドと対象テストファイル — ランナー `test/run-tests.py` をリポジトリ側（どのプラグインディレクトリにも含まれない場所）に追加し、git worktree の最上位から `python3 test/run-tests.py` として実行する。カレントディレクトリを含む git worktree を対象とし、その worktree の `tests/` ディレクトリを読む。対象テストファイルは `python3 -m unittest discover -s tests` が読み込むファイル（ファイル名パターン `test*.py`）で、パス順に並べる。
- **FR2:** 単位への分割と逐次実行 — 対象テストファイルが 20 を超えるとき、パス順に連続した 4 つの単位に分け、各単位のファイル数の差は最大 1 とする。20 以下のときは 1 単位とする。単位は 1 つずつ実行し、並列には実行しない。各単位は worktree の最上位で起動する専用の子 `python3` プロセスで実行し、その子プロセスは `python3 -m unittest discover -s tests` と同じモジュール名とモジュール検索パスで、その単位のファイルだけを読み込む。
- **FR3:** 記録ファイル — JSON の記録ファイル `run-tests-state.json` を worktree 自身の git dir（worktree 内で `git rev-parse --git-dir` を実行した出力）の直下に置く。記録は、テストしたコミット ID（起動時の HEAD）と、単位ごとのファイル一覧と状態（`passed` / `remaining` / `running`）を持つ。子プロセスを起動する前にその単位を `running` として記録し、子プロセスが終わったら終了コード 0 なら `passed`、それ以外なら `remaining` として記録する。記録の書き込みは毎回ファイルを原子的に置き換える（同じディレクトリの一時ファイルに書き、rename する）。記録は作業ツリーの中に書かず、コミットしない。
- **FR4:** 再開の同一性判定 — 起動時、次のすべてを満たすときだけ記録から再開する: 記録が存在し正しい記録として読める、HEAD が記録のコミット ID と等しい、追跡ファイルにコミットされていない変更がない（`git status --porcelain --untracked-files=no` が何も出力しない）。再開するときは状態 `passed` の単位を飛ばし、残りの単位を順に実行する。記録がない・読めない・不正、または HEAD が異なるときは、記録を破棄し、現在の HEAD の新しい記録で最初からやり直す。追跡ファイルにコミットされていない変更があるときは、既存の記録を削除し、全単位を最初から実行し、その実行中は記録を書かない。
- **FR5:** 打ち切りの検出と分割 — FR4 の再開条件を満たす記録で状態 `running` のまま残っている単位は、前回の起動で外部から打ち切られたものとする。その単位をパス順に 2 つの単位に分割し（前半は ceil(n/2) ファイル）、2 つとも状態 `remaining` として打ち切られた単位があった位置に置き、記録を書いてから前半の単位から続ける。テストファイルがちょうど 1 つの打ち切られた単位は分割しない。ランナーは何も実行せず、そのテストファイルのパスと打ち切られたことを出力し、記録を変えずに非 0 で終わる。
- **FR6:** テスト失敗 — 単位の子プロセスが非 0 で終わったとき（テスト 0 件の場合を除く。Error Handling 参照）、その単位を分割せず、以降の単位を実行しない。その単位を `remaining` として記録し、それより前の `passed` の単位はそのまま残し、その単位の失敗出力を表示して非 0 で終わる。
- **FR7:** 完了 — すべての単位が `passed` になったら、記録ファイルを削除して終了コード 0 で終わる。
- **FR8:** リポジトリのテストコマンドの置き換え — `test/README.md`（`Test Execution` / `Unit Tests` 節）に記載している単体テストのコマンドを `python3 test/run-tests.py` にし、単位への分割、記録ファイルの場所、再開の動作を短く説明する。`Test ID format` 節の「ID は `python3 -m unittest discover -s tests` のもとで判定する」という記述は変えない。このフィーチャーの `project.components.main.test_command` は `python3 test/run-tests.py` とする。`em-workflow/` 配下のファイルは変更しない。merge の step 10 のコマンドをそのまま実行するルールも変えない。
- **FR9:** ランナーのテスト — `tests/test_run_tests.py` は、一時ディレクトリに作った使い捨ての git リポジトリ（それぞれに簡単なテストファイルだけの小さな `tests/` を置く）の中で、`test/run-tests.py` をサブプロセスとして実行してランナーを試験する。試験する内容: 1 単位（20 ファイル以下）と 4 単位（20 ファイル超）への分割、再開時に `passed` の単位を飛ばすこと、打ち切られた単位の分割、打ち切られた 1 ファイルの単位での停止、コミット ID が異なるときのやり直し、追跡ファイルに未コミットの変更があるときの記録なしのやり直し、失敗時に分割せず止まること、完了時の記録の削除。打ち切りは単位の状態を `running` にした記録を用意して再現し、プロセスを kill して再現しない。

### Non-Functional Requirements
- **NFR1 - CPU 負荷をかけない:** 単位は並列に実行しない。ランナーのテストは簡単なテストファイルだけを使い、打ち切りを負荷・タイミング・プロセスの kill で再現せず、リポジトリの実際の全スイートを実行しない。
- **NFR2 - 標準ライブラリのみ:** ランナーとそのテストは Python 標準ライブラリだけを使う。
- **NFR3 - merge の worktree 検査に影響しない:** ランナーは作業ツリーの中にファイルを作らず・変えず、追跡ファイルも変えない。merge の `merge-git.py worktree-state` と step 10 の `git status --porcelain --untracked-files=no` / HEAD の検査は、実行の前後で同じ状態を見る（テスト自身が行うことを除く）。
- **NFR4 - 読める進捗出力:** 単位ごとに開始（単位番号とファイル数）と結果を出力する。停止時は理由（テスト失敗、または打ち切られた 1 ファイルの単位）と該当するテストファイルのパスを、worktree の最上位からの相対パスで出力する。

## Implementation Approach

### Architecture

**Component Diagram:**
```
python3 test/run-tests.py （worktree の最上位で実行）
  ├─ git rev-parse / git status          … HEAD、git dir、追跡ファイルの未コミット変更（FR3, FR4）
  ├─ {git dir}/run-tests-state.json      … 記録ファイル（FR3）
  └─ 単位ごとの子 python3 プロセス        … 1 単位ずつ逐次実行（FR2）
        └─ tests/test*.py のうちその単位のファイル
```

### Data Flow

```mermaid
flowchart TD
    A[起動] --> B{git コマンドが成功する}
    B -->|No| X[エラーを出力し非 0 で終了]
    B -->|Yes| C{追跡ファイルに未コミットの変更がある}
    C -->|Yes| D[既存の記録を削除し、記録を書かずに全単位を実行]
    C -->|No| E{記録があり正しく読め、HEAD が記録のコミット ID と等しい}
    E -->|No| F[記録を破棄し、現在の HEAD の新しい記録を作る]
    E -->|Yes| G{running の単位がある}
    G -->|Yes, 2 ファイル以上| H[2 つに分割し remaining として記録]
    G -->|Yes, 1 ファイル| Y[ファイルのパスと打ち切りを出力し、記録を変えず非 0 で終了]
    G -->|No| I[passed の単位を飛ばす]
    F --> J[次の単位を running と記録し子プロセスで実行]
    H --> J
    I --> J
    J --> K{子プロセスの終了コード}
    K -->|0 または テスト 0 件| L[passed と記録]
    K -->|それ以外| Z[remaining と記録し、失敗出力を表示して非 0 で終了]
    L --> M{残りの単位がある}
    M -->|Yes| J
    M -->|No| N[記録ファイルを削除し 0 で終了]
```

記録を書かない実行（D）でも、単位の実行・失敗時の停止・完了は同じ流れをたどる（記録の読み書きだけを行わない）。

### API Design

該当なし

### Database Schema

データベースは使わない。記録ファイル `run-tests-state.json`（JSON）は次を持つ（FR3）。

| 項目 | 型 | 説明 |
|------|----|------|
| コミット ID | 文字列 | テストしたコミット（起動時の HEAD） |
| 単位の並び | 配列 | 各単位はファイル一覧（パス順の文字列の配列）と状態（`passed` / `remaining` / `running`）を持つ |

### Dependencies

**Internal Dependencies:**
- git: `git rev-parse`（HEAD と `--git-dir`）と `git status --porcelain --untracked-files=no` を使う。
- `tests/`: 対象テストファイル（`test*.py`）。

**External Dependencies:**
- なし（Python 標準ライブラリのみ、NFR2）

### File Structure

```
test/
├── run-tests.py          # ランナー（新規、FR1〜FR7）
└── README.md             # 単体テストのコマンドを置き換え（FR8）
tests/
└── test_run_tests.py     # ランナーのテスト（新規、FR9）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/resumable-test-run/**`
- `test-docs/resumable-test-run/**`

`feature-docs/resumable-test-run/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/resumable-test-run/**` covers `test-docs/resumable-test-run/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/resumable-test-run/` directory at all; the declared
`test-docs/resumable-test-run/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests
該当なし（ランナーはサブプロセスとして試験する。Integration Tests を参照）

### Integration Tests
`tests/test_run_tests.py` で、一時ディレクトリに作った使い捨ての git リポジトリの中でランナーをサブプロセスとして実行する（FR9）。

- [ ] TS-1: 簡単なテストファイル 20 個の使い捨てリポジトリでランナーを実行する - 終了コード 0 で、出力が 1 単位を示す。21 個では 4 単位で、各単位のファイル数の差は最大 1、各ファイルは 1 回ずつ実行される（AC-1 / FR1, FR2）
- [ ] TS-2: 使い捨てリポジトリ内の簡単なテストファイルが、実行中にリポジトリの git dir の下の記録ファイルを読む - 自分の単位が `running` で、コミット ID が HEAD と等しい（AC-2 / FR3）
- [ ] TS-3: 現在の HEAD の記録を、単位 1〜2 が `passed`、単位 3 が `running`、単位 4 が `remaining` の状態で用意し、テストファイルは自分の実行を記録するものにしてランナーを実行する - 単位 1〜2 のファイルは実行されず、単位 3 は分割されて両方の半分と単位 4 が実行され、終了コード 0 で、記録が削除される（AC-3, AC-10 / FR4, FR5, FR7）
- [ ] TS-4: コミット ID が異なる記録を用意して実行する（別途、読めない記録ファイルでも行う） - すべてのテストファイルが実行される（AC-4 / FR4）
- [ ] TS-5: HEAD の正しい記録を用意し、追跡ファイルをコミットせずに変更して実行する - すべてのテストファイルが実行され、記録ファイルが残らない（AC-5 / FR4）
- [ ] TS-6: `running` の単位がちょうど 1 ファイルの記録を用意して実行する - 非 0 で終わり、出力にそのファイルのパスがあり、テストファイルは 1 つも実行されず、記録の内容は変わらない（AC-7 / FR5）
- [ ] TS-7: 単位 2 のテストファイル 1 つを失敗させて実行する - 非 0 で終わり、単位 3〜4 は実行されず、単位 2 は分割されずに `remaining`、単位 1 は `passed` と記録される。同じコミットで再度実行すると、単位 1 は飛ばされ、単位 2 は分割されずに実行される（AC-8 / FR6）
- [ ] TS-8: 新規の実行ですべてのテストが通る - 終了コード 0 で、git dir の下に記録ファイルが残らない（AC-9 / FR7）

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected
- [ ] TS-9: `test/README.md` の Unit Tests のコマンドと `em-workflow/` 配下の変更集合を確かめ、リポジトリのスイートを両方のコマンド（`python3 -m unittest discover -s tests` と `python3 test/run-tests.py`）で実行する - README は `python3 test/run-tests.py` を記載し、`em-workflow/` 配下に変更がなく、両方のコマンドで通る（AC-11, AC-12 / FR8, FR9, NFR1）

### Edge Cases
- TS-4、TS-5、TS-6、TS-7 を参照。

### Performance Tests
該当なし（NFR1 のとおり、負荷をかける試験は行わない）

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** 記録が存在しない・読めない・正しい記録でないときは、記録を破棄して最初からやり直す（FR4）。
- **Data Protection:** 記録ファイルは worktree の git dir 直下に置き、作業ツリーの中に書かず、コミットしない（FR3）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 状況 | 終了コード | 出力 | 記録 |
|------|------------|------|------|
| すべての単位が `passed` | 0 | 単位ごとの開始と結果（NFR4） | 削除する（FR7） |
| 単位のテスト失敗 | 非 0 | 失敗の理由、その単位の失敗出力と該当するテストファイルのパス（FR6, NFR4） | その単位を `remaining`、それより前の `passed` はそのまま（FR6） |
| 打ち切られた 1 ファイルの単位 | 非 0 | そのテストファイルのパスと打ち切られたこと（FR5, NFR4） | 変えない（FR5） |
| ランナーが使う git コマンド（`rev-parse`、`status`）の失敗 | 非 0 | エラー | テストを実行しない |

### Edge Cases

- テストが 0 件の単位（unittest が終了コード 5 と "NO TESTS RAN" で終わる）は通過として扱う。
- 追跡されていないファイルは再開の同一性に含めない。merge も追跡されていないファイルを無視し、マージしない。単位の構成は記録を作るときに決まる。
- 単位の実行中のランナーの異常終了は（drain timeout に限らず）その単位を `running` のまま残し、次の起動で打ち切りとして扱う。
- ランナー自身のテストは使い捨てのリポジトリの中で動くので、その記録はそれらのリポジトリの git dir に置かれ、外側の実行の記録には触れない。

## Performance Optimization

### Performance Goals
- 該当なし

### Optimization Strategies
- 単位は並列に実行しない（NFR1）。

### Caching Strategy
- 該当なし

## Assumptions

- AS-1: 再開の仕組みは、このリポジトリの test_command を置き換えるリポジトリのランナースクリプトに置く。em-workflow の merge のコマンドをそのまま実行するルールは変えない。
- AS-2: 打ち切りは、次の起動時に、同じ同一性のもとで状態 `running` のまま残っている単位から検出する。それ以外の異常終了も同じに扱う。
- AS-3: 再開には、HEAD が記録のコミットと等しく、追跡ファイルに未コミットの変更がないことを要する。記録は worktree 自身の git dir（`git rev-parse --git-dir`）に置く。`em-workflow/scripts/merge-git.py` の `worktree_state` が見るのは、登録、進行中の操作のマーカー、MERGE_HEAD、`git status --porcelain=v1 --untracked-files=no` だけで、git dir の下のマーカー以外のファイルはどれも見ない。
- AS-4: 追跡ファイルに未コミットの変更があるとき、ランナーは記録を書かないので、その実行では打ち切り時の分割を使えない。
- AS-5: 打ち切られた 1 ファイルの単位では記録を変えないので、HEAD が変わる・追跡ファイルが変わる・記録が削除されるまで、起動のたびに同じファイルを報告する。
- AS-6: ランナーのパスは `test/run-tests.py`、コマンドは `python3 test/run-tests.py` とする。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

- なし

## References

- 要件定義書: `feature-docs/resumable-test-run/REQUIREMENTS.md`
- テスト実行の説明: `test/README.md`
- merge の worktree 検査: `em-workflow/scripts/merge-git.py`
