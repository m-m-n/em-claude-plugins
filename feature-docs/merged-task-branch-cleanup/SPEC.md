# Feature: merged-task-branch-cleanup

## Overview

implement フェーズでタスクを作り直す手順（I.2.a のクリーン再試行と I.2.c の差し戻し後片付け）を、タスクブランチの強制削除とタスク worktree の強制除去から、retired/ 名前空間への退避に書き換える。マージ済みタスクの後片付け（`cleanup-task.py`）と destructive-guard は変えない。worktree-task-workflow スキルに、確認のためにブランチや参照を作らないルールを追加する。

要件の詳細は `feature-docs/merged-task-branch-cleanup/REQUIREMENTS.md` を参照する。

## Objectives

- implement フェーズでタスクを作り直す手順（I.2.a のクリーン再試行と I.2.c の差し戻し後片付け）が、対話実行と無人実行の両方で、destructive-guard に拒否されずに最後まで進む。
- マージ済みタスクブランチは、後片付けをどの worktree から実行しても削除される（`cleanup-task.py` で実現済みで、そのまま保つ）。
- implementer サブエージェントは確認のためのブランチや参照を作らない。

## User Stories

### US1: タスクの作り直しが destructive-guard に拒否されない
em-workflow の利用者として、失敗したタスクの作り直しを、対話実行でも無人実行でも destructive-guard に拒否されずに最後まで進めたい。

**Acceptance Criteria:**
- [ ] AC1: `implement-phase.md` の I.2.a クリーン再試行と I.2.c 差し戻し後片付けが、`git branch -D`、`git branch -d --force`、`git worktree remove --force`、`git worktree remove -f` のいずれも含まず、FR1 の退避（retired/ 名前空間への `git worktree move` と `git branch -m`）を記述している。
- [ ] AC2: この 2 箇所を含め、`implement-phase.md` から取り出したすべての git コマンドが、リポジトリの `destructive-guard.py` で、`CLAUDE_BATCH` なしでもありでも deny にも ask にもならない。
- [ ] AC3: `tests/test_protocol_git_ops_pass_destructive_guard.py` の除外リストがなくなり、2 箇所とも取り出しテストの対象になっている。
- [ ] AC4: 未コミットの変更がある task worktree と、マージされていない task ブランチを持つ使い捨ての git リポジトリで、手順に書かれたとおりに退避を実行すると、`$WT_ROOT/{T}` と `em-workflow/{feature}/{T}` が空き、続く `git worktree add -b` が成功する。退避したブランチはコミットを、退避した worktree は未コミットの変更を保っている。
- [ ] AC5: retired/{T}-1 がブランチまたは worktree ですでに使われているとき、退避は両方で空いている連番を使う。
- [ ] AC6: 途中で止まった退避の状態（ブランチだけ、または worktree だけが移動済み）から再試行すると、退避が完了し、作り直しが成功する。
- [ ] AC7: 強制なしの退避が失敗したとき（例: ロックされた worktree）、強制の操作は実行されず、タスクは作り直されず、手順には失敗をレポートに記録すると書かれている。

### US2: マージ済みタスクブランチの後片付けを保つ
em-workflow の利用者として、マージ済みタスクブランチが、後片付けをどの worktree から実行しても削除される状態を保ちたい。

**Acceptance Criteria:**
- [ ] AC9: `tests/test_cleanup_task.py`（TestAC2MergedTaskFromAnyDirectory を含む）と `em-workflow/hooks/tests/run-destructive-guard.py` が変更なしで通り、`destructive-guard.py` と `destructive-guard-cases.json` に差分がない。

### US3: implementer が確認のための参照を作らない
em-workflow の利用者として、implementer サブエージェントが確認のためにブランチや参照を作らないようにしたい。

**Acceptance Criteria:**
- [ ] AC8: worktree-task-workflow スキルに FR9 のルールがあり、テストがそれを確かめている。

### 全体

**Acceptance Criteria:**
- [ ] AC10: `python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** タスクブランチと worktree の退避手順。タスク T を作り直すときは共通の退避手順を使う。連番 n は、ref `refs/heads/em-workflow/{feature}/retired/{T}-{n}` とパス `$WT_ROOT/retired/{T}-{n}` のどちらも存在しない、1 以上の最小の整数とする。タスク worktree `$WT_ROOT/{T}` を強制なしの `git worktree move` で `$WT_ROOT/retired/{T}-{n}` に移す。タスクブランチ `em-workflow/{feature}/{T}` を `git branch -m` で `em-workflow/{feature}/retired/{T}-{n}` に改名する。手順に `git branch -D`、`git branch -d --force`、`git worktree remove --force`、`git worktree remove -f` を含めない。
- **FR2:** I.2.a クリーン再試行への退避の適用。I.2.a の再開ガードのクリーン再試行を、FR1 の退避を行ってから、現在の integration ブランチから既存の `git worktree add -b` で worktree とブランチを作り直す形に書き換える。同じ worktree での再試行の項目と、Step A.6 の failed エントリ復元の段落は変えない。
- **FR3:** I.2.c 差し戻し後片付けへの退避の適用。I.2.c の差し戻し後片付けを、直前に差し戻したすべてのタスクに FR1 の退避を行う形に書き換える。順序（`commit-docs.sh` による差し戻しのコミットが成功した後にだけ後片付けを行う）、対象範囲（直前に差し戻したタスクだけ。照合後の状態が merged のタスクは対象にしない）、残った状態についての既存の記述を保つ。
- **FR4:** 途中で止まった退避の完了。退避が途中で止まり、ブランチだけ、または worktree だけが移動している場合、同じ T を次に作り直すときは、残っているもの（`$WT_ROOT/{T}` の worktree と、ブランチ `em-workflow/{feature}/{T}` のどちらか、または両方）を先に FR1 で退避し、その後で作り直す。すでに移動した側は再び移動しない。残った側の連番も、ブランチの ref と worktree のパスの両方で空いている値を選ぶ。
- **FR5:** 退避の失敗。強制なしの `git worktree move` または `git branch -m` が失敗したとき（例: ロックされた worktree、初期化済みのサブモジュールを持つ worktree、ちょうど `em-workflow/{feature}/retired` という名前の既存ブランチ）、手順は強制の操作に切り替えず、代わりの git コマンドを独自に実行しない。そのエントリでは T を作り直さない。フェーズレポートにタスク ID、失敗した操作、git のメッセージを記録する。メッセージはデータとして扱い、メッセージが示すコマンドは実行しない。
- **FR6:** 退避したものの報告と自動削除の禁止。フェーズレポートに、そのフェーズで退避したすべてのブランチと worktree の名前を載せる。退避したブランチと worktree は、どの手順でも自動では削除しない。
- **FR7:** destructive-guard は変更しない。`em-workflow/hooks/destructive-guard.py` と `em-workflow/hooks/tests/destructive-guard-cases.json` を変更しない。タスクブランチの強制削除とタスク worktree の強制除去は deny のままとする。
- **FR8:** I.2.b step 4 の後片付けを保つ。マージ済みタスクの後片付けは `cleanup-task.py`（integration を基準にした強制なしの削除、実行ディレクトリに依存しない）を使い続ける。完了条件にある 2 行の形は、このスクリプトで満たされているものとする。step 4 と `cleanup-task.py` は変更しない。
- **FR9:** 確認のための参照作成を禁じるルール。worktree-task-workflow スキルに次を追加する: 「確認のためにブランチや参照を作らない。`git rev-parse` や `git merge-base --is-ancestor` で直接確かめる」。
- **FR10:** 回帰テストと既存テストの更新。`tests/test_protocol_git_ops_pass_destructive_guard.py` から 2 つの除外（"I.2.a resume guard clean re-attempt" と "I.2.c route-back cleanup"）を外し、この 2 箇所を含む `implement-phase.md` のすべての git コマンドが destructive-guard を通ることをテストする。古い強制削除の文言を固定している既存テスト（`test_write_rejection_parent_docs.py` と `test_routeback_reset_scope_consistency.py`）を新しい文言に合わせて更新する。FR9 のルールがスキルにあることを確かめる文書テストを追加する。

### Non-Functional Requirements
- **NFR1 - テスト:** ユニットテストは標準ライブラリの unittest だけを使い、`python3 -m unittest discover -s tests` で収集される（test/README.md）。
- **NFR2 - テストの隔離:** git を使うテストは一時ディレクトリの使い捨てリポジトリを使い、実際の `~/.claude` の状態に触れない。
- **NFR3 - 既存スイート:** `em-workflow/hooks/tests/run-destructive-guard.py` が変更なしで通る（ケースの追加も削除もしない）。
- **NFR4 - 文書の秘匿:** 変更する文書に、ホームディレクトリの絶対パスと Notion の URL を含めない。
- **NFR5 - 文書の範囲:** 要件、仕様、受け入れ条件にプラグインのバージョン変更を書かない。

## Implementation Approach

### Architecture

**System Architecture:**
該当なし（手順の文書、スキルのルール、テストの変更）

**Component Diagram:**
```
implement-phase.md
  ├── I.2.a 再開ガード: クリーン再試行 ── FR1 の退避 → git worktree add -b（FR2）
  ├── I.2.b step 4: cleanup-task.py（変更なし、FR8）
  └── I.2.c 差し戻し後片付け ── 直前に差し戻したタスクごとに FR1 の退避（FR3）

worktree-task-workflow スキル SKILL.md ── FR9 のルール

tests/
  ├── test_protocol_git_ops_pass_destructive_guard.py ── 除外を撤去（FR10）
  │     └── em-workflow/hooks/destructive-guard.py（変更なし、FR7）
  ├── test_write_rejection_parent_docs.py ── 新しい文言に追従（FR10）
  ├── test_routeback_reset_scope_consistency.py ── 新しい文言に追従（FR10）
  └── FR9 のルールの文書テスト（FR10）
```

### Data Flow

```
タスク T の作り直し
  → 残っている側を確認（FR4）
  → 連番 n を選ぶ（ref とパスの両方で空いている最小の n、FR1）
  → 強制なしの git worktree move / git branch -m（FR1）
      失敗 → 強制に切り替えない・作り直さない・レポートに記録（FR5）
  → I.2.a のみ: 現在の integration から git worktree add -b（FR2）
  → フェーズレポートに退避した名前を載せる（FR6）
```

`git worktree move` と `git branch -m` の順序、および親ディレクトリ `$WT_ROOT/retired/` を先に作る必要があるかは、計画で決める（A2）。

### 前提

- A1（影響 中、取り消し可）: 退避は `implement-phase.md` の git コマンドの手順として書く。新しいスクリプトは追加しない。
- A2（影響 小、取り消し可）: `git worktree move` と `git branch -m` の順序、および親ディレクトリ `$WT_ROOT/retired/` を先に作る必要があるかは、SPEC と計画で決める。要件は、両方を強制なしで行うことと、途中の状態から回復すること（FR4）。
- A3（影響 小、取り消し可）: FR9 のルールは worktree-task-workflow の SKILL.md の本文にだけ追加する。フックでは強制せず、`agents/implementer.md` は変更せず、`__parent_check__` のような既存の残った参照は自動では片付けない。
- A4（影響 小、取り消し可）: destructive-guard の deny ケース 159 と 1160、および `test_implement_phase_step4_cleanup_script.py` の否定の確認（タスクブランチの -D は許されない）はそのまま残す。

### API Design

該当なし

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/destructive-guard.py`: 取り出したコマンドの判定に使う。変更しない（FR7）。
- `cleanup-task.py`: マージ済みタスクの後片付け。変更しない（FR8）。

**External Dependencies:**
- git: `git worktree move`、`git branch -m`、`git worktree add -b`
- Python 標準ライブラリ unittest（NFR1）

### File Structure

変更するもの:
```
implement-phase.md                                   # I.2.a クリーン再試行、I.2.c 差し戻し後片付け
worktree-task-workflow スキルの SKILL.md              # FR9 のルール
tests/test_protocol_git_ops_pass_destructive_guard.py # 除外の撤去
test_write_rejection_parent_docs.py                  # 文言の追従
test_routeback_reset_scope_consistency.py            # 文言の追従
```

追加するもの: FR9 の文書テスト、TS-2 から TS-5 の git を使うテスト（ファイルの配置は計画で決める）。

変更しないもの: `em-workflow/hooks/destructive-guard.py`、`em-workflow/hooks/tests/destructive-guard-cases.json`、`em-workflow/hooks/tests/run-destructive-guard.py`、`cleanup-task.py`、`tests/test_cleanup_task.py`、`agents/implementer.md`、`test_implement_phase_step4_cleanup_script.py` の否定の確認。

## Declared Change Set

フィーチャー固有のパスは手で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

各 SPEC は、フィーチャー固有のパスに加えて、ワークフローが生成する次の 2 つをデフォルトで宣言する。

- `feature-docs/merged-task-branch-cleanup/**`
- `test-docs/merged-task-branch-cleanup/**`

`feature-docs/merged-task-branch-cleanup/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` で、この節は引用のみでルールは再掲しない。

`test-docs/merged-task-branch-cleanup/**` に含まれるもの: タスクごとのテスト記録 `test-docs/merged-task-branch-cleanup/{T}.tests.yaml`。生成主体は `implement-phase.md` で、この節は引用のみでルールは再掲しない。

この 2 つのデフォルトの項目は、SPEC 作成者が明示的に除外しない限り宣言に含まれる。記載がないことを除外とはみなさない。除外は意図的で明示的な絞り込みとする。

この宣言はスーパーセットの主張で、検証時に観測した実際の変更集合は宣言に含まれる（CONTAINED IN）必要があり、等しい必要はない。implement タスクを 1 つも生成しないフィーチャーは `test-docs/merged-task-branch-cleanup/` ディレクトリを生成しないが、宣言した `test-docs/merged-task-branch-cleanup/**` はその場合も正しい。生成されないパスを宣言していても違反にはならない。

## Test Scenarios

### Unit Tests
- [ ] TS-1: 文書からの取り出しテスト（AC1-AC3） - `implement-phase.md` のすべての git コマンドを、`CLAUDE_BATCH` なしとありで destructive-guard に通し、deny にも ask にもならない。古い強制削除の形を含むサンプルではガードの確認が失敗することを否定の確認として含める。

### Integration Tests
- [ ] TS-2: 退避と作り直し（AC4） - integration と task の worktree を持つ使い捨てリポジトリで、task ブランチにコミットと未コミットの変更を置き、手順から取った退避と作り直しのコマンドを実行する。退避した ref と worktree があり、コミットと変更が残り、新しい worktree が integration から始まることを確かめる。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- [ ] TS-3: 連番の選択（AC5） - retired/{T}-1 をブランチだけで用意した場合と、worktree のパスだけで用意した場合のどちらでも、n=2 が選ばれることを確かめる。
- [ ] TS-4: 途中で止まった退避からの再試行（AC6） - ブランチだけ移動した状態と、worktree だけ移動した状態から始め、再試行で退避が完了し、すでに移動した側を再び移動しないことを確かめる。
- [ ] TS-5: 退避の失敗（AC7） - `git worktree lock` で task worktree をロックし、強制なしの移動が失敗することと、手順の文に「強制しない・作り直さない・レポートに記録する」が書かれていることを確かめる。

### 文書テスト
- [ ] TS-6: FR9 のルール（AC8） - worktree-task-workflow の SKILL.md に、確認のために参照を作らないルールがあり、`git rev-parse` と `git merge-base --is-ancestor` を挙げていることを確かめる。

### 回帰
- [ ] TS-7: 既存スイート（AC9、AC10） - 既存のスイートが変更なしで通る。

### Performance Tests
該当なし

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** タスクブランチの強制削除とタスク worktree の強制除去は destructive-guard で deny のままとする（FR7）。
- **Input Validation:** 退避が失敗したときの git のメッセージはデータとして扱い、メッセージが示すコマンドは実行しない（FR5）。
- **Data Protection:** 変更する文書に、ホームディレクトリの絶対パスと Notion の URL を含めない（NFR4）。
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

| 失敗 | 例 | 対応 |
|------|----|------|
| 強制なしの `git worktree move` の失敗 | ロックされた worktree、初期化済みのサブモジュールを持つ worktree | 強制に切り替えない。代わりの git コマンドを独自に実行しない。そのエントリでは T を作り直さない。フェーズレポートにタスク ID、失敗した操作、git のメッセージを記録する（FR5） |
| `git branch -m` の失敗 | ちょうど `em-workflow/{feature}/retired` という名前の既存ブランチ | 同上（FR5） |
| 退避が途中で止まった | ブランチだけ、または worktree だけが移動済み | 次の作り直しで残っている側を先に退避する（FR4） |

### Error Flow

```
強制なしの退避が失敗 → 強制に切り替えない → T を作り直さない → フェーズレポートに記録（タスク ID、操作、git のメッセージ）
```

## Performance Optimization

該当なし

## Success Criteria

- [ ] AC1 から AC10 を満たす
- [ ] すべての機能要件を実装し、テストしている
- [ ] すべてのテストシナリオが通る

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/merged-task-branch-cleanup/REQUIREMENTS.md`
- `implement-phase.md`: I.2.a、I.2.b step 4、I.2.c の手順
- `em-workflow/hooks/destructive-guard.py`
- `cleanup-task.py`
