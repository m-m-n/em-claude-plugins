# Feature: partial-artifact-retry-resume-guard

## Overview

worktree とブランチの片方または両方が欠けた状態で failed になったタスクを retry するとき、
Resume guard が取る手順を `em-workflow/references/implement-phase.md` に定義する。
あわせて、同じ欠陥の再発を検出する doc-contract テストを追加する。

## Objectives

- worktree とブランチの片方または両方が欠けた状態で failed になったタスクを retry するとき、Resume guard が取る手順を `em-workflow/references/implement-phase.md` に定義する。これでレビュー指摘 ad81306f22284a5f（routeback-deferred-findings round 1、medium、unresolved）を解消する。
- 同じ欠陥の再発を検出する doc-contract テストを追加する。

## Acceptance Criteria

- [ ] AC1（FR1, FR3）: `implement-phase.md` の Resume guard の導入部（最初の bullet より前）に、部分欠損の判定が書かれている。ブランチだけ残る、worktree だけ残る、両方欠けるの 3 つの状態と、観測の定義（`$WT_ROOT/{T}` のエントリ、`refs/heads/em-workflow/{feature}/{T}` の解決）が含まれている。
- [ ] AC2（FR2, FR5）: 同じ導入部に、部分欠損のタスクの retry は Clean re-attempt bullet で行い、同じ worktree の再利用はしないことと、両方が残っている場合はこれまでどおり同じ worktree を再利用することが書かれている。
- [ ] AC3（FR4）: 同じ導入部の規定から、対話の retry、batch の自動 retry、infra 自動再開後の retry に適用されると読める。
- [ ] AC4（FR6）: 導入部に新しい git コマンドのスパンが無く、強制オプションの形（`git branch -D`、`git branch -d --force`、`git worktree remove --force` / `-f`）も無い。
- [ ] AC5（FR7, NFR5）: 新しい doc-contract テストのモジュールが AC1 から AC4 を確かめる。各規定について、取り除いた偽造テキストと変更前の導入部の原文で失敗する negative proof を持ち、標準ライブラリしか import していない。
- [ ] AC6（NFR1, NFR2, NFR3, NFR4）: `python3 -m unittest discover -s tests` がすべて通る。既存のテストモジュールは変更されていない。

## Technical Requirements

### Functional Requirements

- **FR1: 部分欠損の判定** — retry に選ばれた失敗タスク T について、Step I.2.a で `git worktree add -b` を実行する前に、worktree 側とブランチ側を観測する。定義は set-aside 段落と同じで、worktree 側は `$WT_ROOT/{T}` にエントリがあれば存在、ブランチ側は `refs/heads/em-workflow/{feature}/{T}` が解決できれば存在とする。どちらか一方でも無ければ部分欠損と判定する。判定には journal の reason（orphaned / stale-launched / 停止ツール由来）を使わない。
- **FR2: 部分欠損の retry は Clean re-attempt** — 部分欠損（ブランチだけ残る、worktree だけ残る、両方欠ける）のタスクの retry は、同じ worktree の再利用ではなく、Resume guard の既存の Clean re-attempt bullet で行う。set-aside 段落が残っている側だけを `retired/{T}-{n}` に退避する（両方欠けていれば退避するものは無い）。set-aside に失敗が無かったときだけ、現在の統合ブランチから `git worktree add -b` で worktree とブランチを作り直し、新しい implementer を起動する。
- **FR3: 記載位置** — FR1 と FR2 の規定は、Resume guard の導入部（`**Resume guard**:` で始まり、最初の bullet の直前で終わる部分）に書く。3 つ目のトップレベル bullet は作らない。
- **FR4: 適用範囲** — FR2 は、I.2.c の対話の retry、batch の 1 回だけの自動 retry（`implement.failed-task`）、infra 自動再開後の retry（`**Retry after an infra auto-resume**`）のすべてに適用されると、導入部の規定から読めるようにする。
- **FR5: 両方ありの場合は変えない** — worktree とブランチの両方が残っている失敗タスクの retry は、これまでどおり既存の Retry on the same worktree bullet で同じ worktree を再利用する。
- **FR6: 安全性の維持** — 新しい規定は git コマンドを追加しない。Clean re-attempt bullet、set-aside 段落、既存の `git worktree add -b` だけを引用して使う。強制オプション付きの操作、削除、worktree 登録の自動解除も加えない。set-aside が失敗したときは、既存の set-aside 段落の処理（その場で止まる、そのエントリから外す、終端かどうかの判定、set-aside-failed の記録）に従う。退避したものを残すことは、既存の『no procedure in this document deletes a set-aside branch or worktree automatically』で決まっているので、改めて書かない。
- **FR7: 回帰テスト** — 標準ライブラリだけを使う doc-contract テストのモジュールを新しく追加する。Resume guard の導入部が FR1、FR2、FR4、FR5 の規定を最初の bullet より前に持ち、FR6 のとおり新しい git コマンドも強制オプションの形も書いていないことを確かめる。照合に使う規定ごとに negative proof を付ける（規定を取り除いた偽造テキストと、変更前の導入部の原文で失敗することを示す）。

### Non-Functional Requirements

- **NFR1:** `tests/test_implement_phase_task_set_aside_docs.py` が固定している文言を壊さない。Resume guard の Retry bullet、Step A.6 の段落、I.2.c の retry bullet、Batch mode の段落はバイト単位で同一のまま。Resume guard のトップレベル bullet（行頭が `- `）はちょうど 2 つのまま。set-aside 段落の git コマンドは ref check、worktree move、branch rename の 3 つのまま。I.2.a に強制オプションの形を書かない。I.2.c は変更しない（I.2.c に `rework` と `append` が現れないという制約を守るため）。
- **NFR2:** I.2.b は変更しない。SC6 の reason code（バッククォート付き）を I.2.b の外に書かない（`tests/test_stale_launched_missing_artifacts_doc_contract.py` の `TestSC6ReasonCodePlacementConfinedToI2b`）。
- **NFR3:** `references/batch-mode.md` の `implement.failed-task` 行と、I.2.a 選択規則の `(on its kept worktree via the resume guard below)` は書き換えない。部分欠損の扱いは Resume guard の導入部の規定で決める。
- **NFR4:** 文書とテストに、ホームディレクトリの絶対パスと Notion URL を書かない。
- **NFR5:** テストは Python 標準ライブラリの unittest だけを使う。照合は空白を正規化した文字列で行い、照合に使う文言はモジュールレベルの定数にする。既存のテストモジュールは変更しない。
- **NFR6:** plugin の version は変更しない（main への push 時に Actions が patch を上げる）。

## Implementation Approach

### 変更対象

- `em-workflow/references/implement-phase.md` — Resume guard の導入部に FR1、FR2、FR4、FR5 の規定を書く（FR3）。トップレベル bullet、set-aside 段落、I.2.a の選択規則、I.2.b、I.2.c、Step A.6 の段落は変更しない（NFR1、NFR2、NFR3）。
- `tests/` 配下 — 新しい doc-contract テストのモジュールを 1 つ追加する（FR7、NFR5）。既存のテストモジュールは変更しない。

変更しないもの:

- `em-workflow/references/batch-mode.md`（NFR3）
- plugin の version（NFR6）

### Dependencies

**Internal Dependencies:**

- Resume guard の Clean re-attempt bullet と set-aside 段落: FR2 と FR6 は既存の手順を引用して使う。
- `tests/test_implement_phase_task_set_aside_docs.py`、`tests/test_stale_launched_missing_artifacts_doc_contract.py`: 既存の固定文言を壊さない（NFR1、NFR2）。

**External Dependencies:**

- Python 標準ライブラリの unittest（NFR5）。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/partial-artifact-retry-resume-guard/**`
- `test-docs/partial-artifact-retry-resume-guard/**`

`feature-docs/partial-artifact-retry-resume-guard/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/partial-artifact-retry-resume-guard/**` covers `test-docs/partial-artifact-retry-resume-guard/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/partial-artifact-retry-resume-guard/` directory at all; the declared
`test-docs/partial-artifact-retry-resume-guard/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1（AC1）: Resume guard の導入部（`**Resume guard**` から `- Retry on the same worktree` の直前まで）を切り出し、部分欠損の 3 つの状態と観測の定義を表す定数文言がすべて含まれることを確かめる。各文言を取り除いた偽造テキストでは検出されることも確かめる。
- [ ] TS-2（AC2）: 導入部に『部分欠損の retry は Clean re-attempt で、同じ worktree の再利用ではない』と『両方ありなら同じ worktree を再利用する』の文言があることを確かめる。変更前の導入部の原文にはこれらが無いことを negative proof として確かめる。
- [ ] TS-3（AC3）: 導入部に、対話の retry、batch の自動 retry、infra 自動再開後の retry を指す文言がそろっていることを確かめる。
- [ ] TS-4（AC4）: 導入部から git コマンドのスパンを抜き出し、既存の `git worktree add -b` 以外が無いことを確かめる。強制オプションの 4 つの形が無いことも確かめる。偽造した強制オプションの形を足すと検出されることを確かめる。
- [ ] TS-5（AC1）: 規定が最初のトップレベル bullet より前にあり、トップレベル bullet が 2 つのままであることを確かめる。
- [ ] TS-6（AC5）: AST を使って、モジュールが標準ライブラリしか import していないことを確かめる。

### Integration Tests

- [ ] TS-7（AC6）: `python3 -m unittest discover -s tests` を実行し、すべて通ることを確かめる。

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected

## Assumptions

- a1: 部分欠損かどうかは retry の起動時点の観測で判定し、journal の reason では分岐しない。
- a2: Step A.6 の failed からの復元で、部分欠損のタスクが復元された場合の扱いは今回の範囲に含めない。
- a3: `git worktree add -b` が失敗したときの専用の処理は追加しない。
- a4: I.2.c、I.2.b、`batch-mode.md` の文言は変更しない。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

なし。
