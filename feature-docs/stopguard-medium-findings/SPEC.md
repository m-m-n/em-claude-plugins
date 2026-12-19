# Feature: stopguard-medium-findings

## Overview

stopguard-worktree-paths のレビュー round 1 で `em-workflow/hooks/queue_stop_guard.py` に出た medium 指摘 5 件を解消する。フックは fail-open の安全網のまま保つ。要件定義は `feature-docs/stopguard-medium-findings/REQUIREMENTS.md` にある。

## Objectives

- stopguard-worktree-paths のレビュー round 1 の medium 指摘 5 件を解消する。
    - 7b7f078c1177e6db: 列挙ルートを探す上方向の探索に上限が無い
    - 5cd04c078b057691: Stop ごとの列挙コスト
    - f60c814d2cee2d34: ルートの解決が Stop ペイロードの cwd を使っていない
    - 5dffcf7cf52a0f0d: `read_journal` の古くなった分岐と docstring
    - 2a2d6dd325e272bb: レイアウトのパスが重複している
- フックを fail-open の安全網のまま保つ。どの変更も、セッションを止める経路を増やさない。

## Acceptance Criteria

- [ ] AC1 (FR1): $HOME が、補充できる in-progress のフィーチャーを持つ `.claude/worktrees/em-workflow` を直下に持つディレクトリを指しているとき、その $HOME 配下の、自前のレイアウトを持たないプロジェクトディレクトリを cwd とする Stop は、stderr を空のまま exit 0 で終わる。$HOME が別の場所を指しているときは、同じレイアウトでブロックする（exit 2）。
- [ ] AC2 (FR1): $HOME 配下にあり、自前の `.claude/worktrees/em-workflow` を持つプロジェクトは、プロジェクトルートからでも integration worktree の中からでも、これまでどおり解決され、ブロックする。
- [ ] AC3 (FR2): `candidate_is_fresh` が `implement_in_progress` より先に評価される。鮮度で外れる候補では `implement_in_progress` が呼ばれず、新しい候補では呼ばれる。
- [ ] AC4 (FR3): ルート解決が `data.get("cwd") or os.getcwd()` の形をとる。ペイロードの cwd がフィクスチャのルートを指していれば、プロセスの cwd が無関係な空ディレクトリでもブロックする。cwd を持たないペイロードは、引き続きプロセスの cwd から解決する。文字列でないペイロードの cwd は exit 0 で終わる。
- [ ] AC5 (FR4): `read_journal` の docstring が integration worktree のレイアウトを説明し、ディレクトリ不在の分岐に入る条件を書いている。直接のユニットテストが 3 つの結果すべてを固定する。ディレクトリが無ければ None、ディレクトリがありファイルが無ければ `{}`、開けないジャーナルのパスなら None。
- [ ] AC6 (FR5): `.claude/worktrees/em-workflow` が `queue_stop_guard.py` のモジュールレベル定数として 1 回だけ定義され、フック内の他のコード式はそれを繰り返さない。ソースレベルのテストがこれを固定する。
- [ ] AC7 (NFR2): fail-open の約束が守られる。想定外の状態は何も出力せず exit 0 で終わる。既存の fail-open、非ブロック、上限、所有判定、再利用 task id のテストがすべて、変更なしで通る。
- [ ] AC8 (FR1, FR2, FR3, FR4, FR5, NFR1, NFR2, NFR3, NFR4): `python3 -m unittest discover -s tests` が通る。

## Technical Requirements

### Functional Requirements
- **FR1:** 列挙ルートの探索をペイロードの cwd から始め、$HOME の手前で止める。`find_worktrees_root` は、FR3 で決まる開始ディレクトリ（`os.path.abspath` で絶対パスにしたもの）から上方向にたどり、各ディレクトリに `.claude/worktrees/em-workflow` サブディレクトリがあるかを調べる。開始ディレクトリが $HOME 自身か $HOME の配下にあるとき（絶対パスの文字列をパスの要素ごとに比べて判定する）、探索は $HOME 自身とその祖先を一切調べない。そのため、$HOME の直下やそれより上にある `.claude/worktrees/em-workflow` は列挙ルートとして採用されない。開始ディレクトリが $HOME の配下にないときは、これまでどおりファイルシステムのルートまでたどる。ルートが見つからないときは、フックは何も出力せず exit 0 で終わる。
- **FR2:** 鮮度の判定を `implement_in_progress` より先に行う。`active_candidates` の中で、`candidate_is_fresh`（stat 1 回）を `implement_in_progress`（`workflow.yaml` の全体読み込み）より先に評価する。鮮度で外れた候補は、その `workflow.yaml` を読まずに除外する。結果の候補集合と、その identity の昇順の並びは変わらない。
- **FR3:** ルート解決の入力を Stop ペイロードの cwd から取る。`hook_main` は `data.get("cwd") or os.getcwd()` を `find_worktrees_root` に渡す（`bash_guard.py` と同じ形）。ペイロードの cwd が無い・null・空のときは、プロセスの cwd を使う。ペイロードの cwd が文字列でない真値のときは、`find_worktrees_root` が None を返し、フックは exit 0 で終わる。
- **FR4:** `read_journal` のディレクトリ不在の分岐を残し、文書化する。`read_journal` は、ジャーナルファイルが無く、そのディレクトリも無いときに None を返す分岐を残す。docstring を integration worktree のレイアウトに合わせて書き直す。ジャーナルのディレクトリは列挙した `workflow.yaml` の祖先にあたるので、この分岐に入るのは、列挙から読み込みまでの間にそのディレクトリが消えたときだけである。None を返してそのフィーチャーを飛ばす（fail-open）。他の振る舞いは変えずに docstring に書く。ファイルが無くディレクトリがあるときは `{}` を返し、open でそれ以外の OSError が出たときは None を返す。
- **FR5:** レイアウトのルートをフック内のモジュールレベル定数として 1 回だけ定義する。`.claude/worktrees/em-workflow` は `queue_stop_guard.py` のモジュールレベル定数として 1 回だけ定義する。フック内でレイアウトのルートを使うコードはすべてその定数を参照し、リテラルを繰り返すコード式は置かない。テストスイートはレイアウトのリテラルを自前で持ち、フックの定数を import しない。

### Non-Functional Requirements
- **NFR1 - Dependencies:** Python 標準ライブラリだけを使う。subprocess も git の toplevel の問い合わせも使わない。フックのソースは引き続き `subprocess`、`rev-parse`、`show-toplevel`、`find_project_root` のどれも含まない（`TestQueueStopGuardStdlibOnly` で固定）。
- **NFR2 - Reliability (fail-open):** fail-open を保つ。不正な stdin、dict でないペイロード、文字列でないペイロードの cwd、読めない・不正な入力、失敗した stat、列挙ルートが無いこと、処理されない例外のどれも、何も出力せず exit 0 で終わる。これまで exit 0 だった条件を exit 2 にする変更は入れない。
- **NFR3 - Performance:** Stop ごとのコストを増やさない。FR1 が加えるファイルシステムへのアクセスは、調べるディレクトリごとの既存の isdir だけで、それに環境変数からの $HOME の読み取りが加わる。FR2 は鮮度で外れる候補の `workflow.yaml` の全体読み込みを無くす。
- **NFR4 - Scope containment:** `queue_launch_guard.py`、`queue_failure_net.py`、`queue_taskstop_net.py` は変更しない（`queue_taskstop_net.py` 自身の `find_worktrees_root` を含む）。所有判定と曖昧さの拒否（`select_owned_unique_matches`）、ジャーナルとサイドカーの場所、`MAX_PARALLEL_IMPLEMENTERS` のスロット計算、3 回連続ブロックの上限、再利用された task id の除外は、今の意味を保つ。

## Implementation Approach

### Architecture

変更対象は `em-workflow/hooks/queue_stop_guard.py` の次の箇所。

| 箇所 | 要件 |
|------|------|
| モジュールレベル定数（レイアウトのルート） | FR5 |
| `find_worktrees_root` | FR1, FR5 |
| `hook_main`（`find_worktrees_root` への入力） | FR3 |
| `active_candidates`（`candidate_is_fresh` と `implement_in_progress` の評価順） | FR2 |
| `read_journal`（docstring） | FR4 |

テストは `tests/test_queue_stop_guard.py` に追加する。

### Data Flow

```
Stop ペイロード (stdin)
  → hook_main: data.get("cwd") or os.getcwd()            (FR3)
  → find_worktrees_root: 開始ディレクトリから上方向に探索、
      $HOME 配下の開始なら $HOME 自身と祖先は調べない      (FR1)
  → active_candidates: candidate_is_fresh → implement_in_progress   (FR2)
  → read_journal                                          (FR4)
```

### Dependencies

**Internal Dependencies:**
- `select_owned_unique_matches`: `active_candidates` から呼ばれる。意味は変えない（NFR4）。

**External Dependencies:**
- Python 標準ライブラリのみ（NFR1）。

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/stopguard-medium-findings/**`
- `test-docs/stopguard-medium-findings/**`

`feature-docs/stopguard-medium-findings/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/stopguard-medium-findings/**` covers `test-docs/stopguard-medium-findings/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/stopguard-medium-findings/` directory at all; the declared
`test-docs/stopguard-medium-findings/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Scenarios
- [ ] TS-1: サブプロセスのテスト（AC1 / FR1）。`tmp/home` に `.claude/worktrees/em-workflow/<feature>/integration/feature-docs/<feature>/workflow.yaml` を置き、implement を in_progress、未起動のタスクありにする。サブプロセスの環境で `HOME=tmp/home` とし、ペイロードの cwd とプロセスの cwd を、自前のレイアウトを持たない `tmp/home/proj` にする - exit 0 で stderr が空。対照として、同じフィクスチャで HOME を無関係な一時ディレクトリにすると exit 2。
- [ ] TS-2: サブプロセスのテスト（AC2 / FR1）。`HOME=tmp/home` とし、レイアウトを `tmp/home/proj/.claude/worktrees/em-workflow` の下に置く。`tmp/home/proj` から実行した場合と、その integration worktree から実行した場合 - どちらも exit 2 で、stderr は同一。
- [ ] TS-3: モジュールを読み込むテスト（AC3 / FR2。既存の `_load_hook_module` と同じくバイトコードの生成を抑える）。`implement_in_progress` を呼び出しを記録するモックで差し替え、フィクスチャに対して `active_candidates` を呼ぶ - ジャーナルの mtime が古いとモックは呼ばれず、候補は除外される。mtime が新しいとモックが呼ばれる。
- [ ] TS-4: サブプロセスのテスト（AC4 / FR3）- (a) プロセスの cwd が空の一時ディレクトリで、ペイロードが `{"cwd": <フィクスチャのルート>}` のとき、フィーチャー名を示して exit 2。(b) cwd を持たないペイロードで、プロセスの cwd がフィクスチャのルートのとき exit 2。(c) ペイロードが `{"cwd": 123}` で、プロセスの cwd がフィクスチャのルートのとき、Traceback を出さず exit 0。
- [ ] TS-5: モジュールを読み込む `read_journal` のユニットテスト（AC5 / FR4）- 親ディレクトリが存在しないパスは None。`journal.jsonl` を持たない既存のディレクトリは `{}`。ジャーナルのパス自体がディレクトリ（open で OSError）のときは None。
- [ ] TS-6: フックのソースに対する AST のテスト（AC6 / FR5）- レイアウトのリテラルはモジュールレベルの定数代入 1 か所にだけ現れ、`find_worktrees_root` はその定数名を参照する。docstring の文章は検査から外す。
- [ ] TS-7: 既存スイートの回帰（AC7, AC8 / FR1, FR2, FR3, FR4, FR5, NFR1, NFR2, NFR3, NFR4）- 既存の `tests/test_queue_stop_guard.py` のスイート全体（`TestQueueStopGuardRealLayoutAncestorWalk`（8 階層の深さのサブディレクトリ）、`TestQueueStopGuardFailOpen`、`TestQueueStopGuardStdlibOnly` を含む）が、追加を除き変更なしで、`python3 -m unittest discover -s tests` のもとで通る。

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

### Edge Cases
- ペイロードの cwd が無い・null・空: プロセスの cwd を使う（FR3）。
- ペイロードの cwd が文字列でない真値: exit 0（FR3、TS-4 (c)）。
- 列挙ルートが見つからない: 何も出力せず exit 0（FR1）。
- ジャーナルのディレクトリが列挙から読み込みまでの間に消える: `read_journal` が None を返し、そのフィーチャーを飛ばす（FR4、TS-5）。

## Security Considerations

該当なし

## Error Handling

エラーはすべて fail-open で扱う。想定外の状態では何も出力せず exit 0 で終わる（NFR2）。

## Performance Optimization

### Performance Goals
- Stop ごとのコストを増やさない（NFR3）。

### Optimization Strategies
- 評価順の入れ替え: `candidate_is_fresh` を `implement_in_progress` より先に評価し、鮮度で外れる候補の `workflow.yaml` を読まない（FR2）。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Documentation is complete
- [ ] Code review is completed

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし

## Assumptions

- a1: $HOME を空でない絶対パスとして決められないときは、$HOME の境界を適用せず、探索はこれまでどおりに動く。
- a2: $HOME との比較は、シンボリックリンクを解決せず、絶対パスの文字列をパスの要素ごとに比べて行う。シンボリックリンクを経由してだけ $HOME に至る cwd は、$HOME の外として扱う。
- a3: 遅延列挙（`active_candidates` のジェネレーター化、指摘 5cd04c078b057691 の要因 a）は対象外とする。
- a4: 指摘 5cd04c078b057691 の重複 identity の要因は変更不要とする。ベースリビジョンの `select_owned_unique_matches`（`queue_stop_guard.py` 734-790 行、`active_candidates` から呼ばれる）が、ファイルを読む前に重複 identity を落としている。
- a5: 所有判定と曖昧さの拒否（round 1 の high 指摘）、および `queue_launch_guard.py`・`queue_failure_net.py`・`queue_taskstop_net.py` のパス解決は対象外とする。

## References

- 要件定義書: `feature-docs/stopguard-medium-findings/REQUIREMENTS.md`
