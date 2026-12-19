---
title: "stopguard-medium-findings"
created_date: 2026-11-30
status: draft
---

# stopguard-medium-findings - 要件定義書

## 1. 概要

### 1.1 背景
stopguard-worktree-paths のレビュー round 1 で、`em-workflow/hooks/queue_stop_guard.py` に medium の指摘が 5 件出た。

| 指摘 ID | 内容 |
|---------|------|
| 7b7f078c1177e6db | 列挙ルートを探す上方向の探索に上限が無い |
| 5cd04c078b057691 | Stop ごとの列挙コスト |
| f60c814d2cee2d34 | ルートの解決が Stop ペイロードの cwd を使っていない |
| 5dffcf7cf52a0f0d | `read_journal` の古くなった分岐と docstring |
| 2a2d6dd325e272bb | レイアウトのパスが重複している |

### 1.2 目的
- 上の 5 件の medium 指摘を解消する。
- フックを fail-open の安全網のまま保つ。セッションを止める経路を増やす変更は入れない。

### 1.3 スコープ
**対象**:
- `em-workflow/hooks/queue_stop_guard.py`
- `tests/test_queue_stop_guard.py`（テストの追加）

**対象外**:
- `queue_launch_guard.py`、`queue_failure_net.py`、`queue_taskstop_net.py` の変更（`queue_taskstop_net.py` 自身の `find_worktrees_root` を含む）。
- 所有判定と曖昧さの拒否（round 1 の high 指摘）、および `queue_launch_guard.py`・`queue_failure_net.py`・`queue_taskstop_net.py` のパス解決。
- 遅延列挙（`active_candidates` のジェネレーター化。指摘 5cd04c078b057691 の要因 a）。

## 2. ビジネス要件

### 2.1 ビジネス目標
- stopguard-worktree-paths のレビュー round 1 で出た medium 指摘 5 件（7b7f078c1177e6db、5cd04c078b057691、f60c814d2cee2d34、5dffcf7cf52a0f0d、2a2d6dd325e272bb）を解消する。
- フックを fail-open の安全網のまま保つ。どの変更も、セッションを止める経路を増やさない。

### 2.2 対象ユーザー
該当なし

### 2.3 期待される効果
- 上の 5 件の medium 指摘が解消される。
- fail-open の性質が保たれる。

## 3. ユースケース

該当なし

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 |
|----|--------|------|
| FR1 | 列挙ルートの探索をペイロードの cwd から始め、$HOME の手前で止める | `find_worktrees_root` の上方向の探索が $HOME 自身とその祖先を調べない |
| FR2 | 鮮度の判定を `implement_in_progress` より先に行う | 鮮度で外れる候補の `workflow.yaml` を読まない |
| FR3 | ルート解決の入力を Stop ペイロードの cwd から取る | `data.get("cwd") or os.getcwd()` を `find_worktrees_root` に渡す |
| FR4 | `read_journal` のディレクトリ不在の分岐を残し、文書化する | docstring を integration worktree のレイアウトに合わせて書き直す |
| FR5 | レイアウトのルートをフック内のモジュールレベル定数として 1 回だけ定義する | `.claude/worktrees/em-workflow` のリテラルを繰り返さない |

### 4.2 機能詳細

#### FR1: 列挙ルートの探索をペイロードの cwd から始め、$HOME の手前で止める

**説明**:
- `find_worktrees_root` は、FR3 で決まる開始ディレクトリ（`os.path.abspath` で絶対パスにしたもの）から上方向にたどり、各ディレクトリに `.claude/worktrees/em-workflow` サブディレクトリがあるかを調べる。
- 開始ディレクトリが $HOME 自身か $HOME の配下にあるとき（絶対パスの文字列をパスの要素ごとに比べて判定する）、探索は $HOME 自身とその祖先を一切調べない。
    - $HOME の直下やそれより上にある `.claude/worktrees/em-workflow` は、列挙ルートとして採用されない。
- 開始ディレクトリが $HOME の配下にないときは、これまでどおりファイルシステムのルートまでたどる。
- ルートが見つからないときは、フックは何も出力せず exit 0 で終わる。

**入力**:
- 開始ディレクトリ: 文字列 - FR3 で決まるパス
- $HOME: 環境変数

**出力**:
- 列挙ルート、または None

**エラーケース**:
| 条件 | 対応 |
|------|------|
| ルートが見つからない | 何も出力せず exit 0 |

#### FR2: 鮮度の判定を `implement_in_progress` より先に行う

**説明**:
- `active_candidates` の中で、`candidate_is_fresh`（stat 1 回）を `implement_in_progress`（`workflow.yaml` の全体読み込み）より先に評価する。
- 鮮度で外れた候補は、その `workflow.yaml` を読まずに除外する。
- 結果の候補集合と、その identity の昇順の並びは変わらない。

#### FR3: ルート解決の入力を Stop ペイロードの cwd から取る

**説明**:
- `hook_main` は `data.get("cwd") or os.getcwd()` を `find_worktrees_root` に渡す。`bash_guard.py` と同じ形にする。
- ペイロードの cwd が無い・null・空のときは、プロセスの cwd を使う。
- ペイロードの cwd が文字列でない真値のときは、`find_worktrees_root` が None を返し、フックは exit 0 で終わる。

**エラーケース**:
| 条件 | 対応 |
|------|------|
| ペイロードの cwd が無い・null・空 | プロセスの cwd を使う |
| ペイロードの cwd が文字列でない真値 | `find_worktrees_root` が None を返し、exit 0 |

#### FR4: `read_journal` のディレクトリ不在の分岐を残し、文書化する

**説明**:
- `read_journal` は、ジャーナルファイルが無く、そのディレクトリも無いときに None を返す分岐を残す。
- docstring を integration worktree のレイアウトに合わせて書き直す。
    - ジャーナルのディレクトリは、列挙した `workflow.yaml` の祖先にあたる。
    - そのため、この分岐に入るのは、列挙から読み込みまでの間にそのディレクトリが消えたときだけである。
    - None を返し、そのフィーチャーを飛ばす（fail-open）。
- 他の振る舞いは変えず、docstring に書く。
    - ファイルが無くディレクトリがあるときは `{}` を返す。
    - open でそれ以外の OSError が出たときは None を返す。

**出力**:
| 条件 | 戻り値 |
|------|--------|
| ディレクトリが無い | None |
| ディレクトリはあり、ファイルが無い | `{}` |
| open でそれ以外の OSError | None |

#### FR5: レイアウトのルートをフック内のモジュールレベル定数として 1 回だけ定義する

**説明**:
- `.claude/worktrees/em-workflow` は、`queue_stop_guard.py` のモジュールレベル定数として 1 回だけ定義する。
- フック内でレイアウトのルートを使うコードはすべてその定数を参照し、リテラルを繰り返すコード式は置かない。
- テストスイートはレイアウトのリテラルを自前で持ち、フックの定数を import しない。

## 5. 非機能要件

| ID | 名前 | 要件 |
|----|------|------|
| NFR1 | 依存 | Python 標準ライブラリだけを使う。subprocess も git の toplevel の問い合わせも使わない。フックのソースは引き続き `subprocess`、`rev-parse`、`show-toplevel`、`find_project_root` のどれも含まない（`TestQueueStopGuardStdlibOnly` で固定）。 |
| NFR2 | 信頼性（fail-open） | fail-open を保つ。不正な stdin、dict でないペイロード、文字列でないペイロードの cwd、読めない・不正な入力、失敗した stat、列挙ルートが無いこと、処理されない例外のどれも、何も出力せず exit 0 で終わる。これまで exit 0 だった条件を exit 2 にする変更は入れない。 |
| NFR3 | 性能 | Stop ごとのコストを増やさない。FR1 が加えるファイルシステムへのアクセスは、調べるディレクトリごとの既存の isdir だけで、それに環境変数からの $HOME の読み取りが加わる。FR2 は鮮度で外れる候補の `workflow.yaml` の全体読み込みを無くす。 |
| NFR4 | 範囲の限定 | `queue_launch_guard.py`、`queue_failure_net.py`、`queue_taskstop_net.py` は変更しない（`queue_taskstop_net.py` 自身の `find_worktrees_root` を含む）。所有判定と曖昧さの拒否（`select_owned_unique_matches`）、ジャーナルとサイドカーの場所、`MAX_PARALLEL_IMPLEMENTERS` のスロット計算、3 回連続ブロックの上限、再利用された task id の除外は、今の意味を保つ。 |

## 6. UI/UX要件

該当なし

## 7. データ要件

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約
- Python 標準ライブラリだけを使う（NFR1）。
- subprocess と git の toplevel の問い合わせを使わない（NFR1）。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/stopguard-medium-findings/**`
- `test-docs/stopguard-medium-findings/**`

`feature-docs/stopguard-medium-findings/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/stopguard-medium-findings/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/stopguard-medium-findings/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/stopguard-medium-findings/` ディレクトリを生成しないが、宣言された `test-docs/stopguard-medium-findings/**` は依然として正しい。

## 10. 想定される課題とリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1）: $HOME が、補充できる in-progress のフィーチャーを持つ `.claude/worktrees/em-workflow` を直下に持つディレクトリを指しているとき、その $HOME 配下の、自前のレイアウトを持たないプロジェクトディレクトリを cwd とする Stop は、stderr を空のまま exit 0 で終わる。$HOME が別の場所を指しているときは、同じレイアウトでブロックする（exit 2）。
- [ ] AC2（FR1）: $HOME 配下にあり、自前の `.claude/worktrees/em-workflow` を持つプロジェクトは、プロジェクトルートからでも integration worktree の中からでも、これまでどおり解決され、ブロックする。
- [ ] AC3（FR2）: `candidate_is_fresh` が `implement_in_progress` より先に評価される。鮮度で外れる候補では `implement_in_progress` が呼ばれず、新しい候補では呼ばれる。
- [ ] AC4（FR3）: ルート解決が `data.get("cwd") or os.getcwd()` の形をとる。ペイロードの cwd がフィクスチャのルートを指していれば、プロセスの cwd が無関係な空ディレクトリでもブロックする。cwd を持たないペイロードは、引き続きプロセスの cwd から解決する。文字列でないペイロードの cwd は exit 0 で終わる。
- [ ] AC5（FR4）: `read_journal` の docstring が integration worktree のレイアウトを説明し、ディレクトリ不在の分岐に入る条件を書いている。直接のユニットテストが 3 つの結果すべてを固定する。ディレクトリが無ければ None、ディレクトリがありファイルが無ければ `{}`、開けないジャーナルのパスなら None。
- [ ] AC6（FR5）: `.claude/worktrees/em-workflow` が `queue_stop_guard.py` のモジュールレベル定数として 1 回だけ定義され、フック内の他のコード式はそれを繰り返さない。ソースレベルのテストがこれを固定する。
- [ ] AC7（NFR2）: fail-open の約束が守られる。想定外の状態は何も出力せず exit 0 で終わる。既存の fail-open、非ブロック、上限、所有判定、再利用 task id のテストがすべて、変更なしで通る。
- [ ] AC8（FR1、FR2、FR3、FR4、FR5、NFR1、NFR2、NFR3、NFR4）: `python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] TS1（AC1）: サブプロセスのテスト。`tmp/home` に `.claude/worktrees/em-workflow/<feature>/integration/feature-docs/<feature>/workflow.yaml` を置き、implement を in_progress、未起動のタスクありにする。サブプロセスの環境で `HOME=tmp/home` とし、ペイロードの cwd とプロセスの cwd を、自前のレイアウトを持たない `tmp/home/proj` にする。exit 0 と空の stderr を期待する。対照として、同じフィクスチャで HOME を無関係な一時ディレクトリにすると exit 2 になる。
- [ ] TS2（AC2）: サブプロセスのテスト。`HOME=tmp/home` とし、レイアウトを `tmp/home/proj/.claude/worktrees/em-workflow` の下に置く。`tmp/home/proj` から実行した場合と、その integration worktree から実行した場合の両方で、exit 2 と同一の stderr になる。
- [ ] TS3（AC3）: モジュールを読み込むテスト（既存の `_load_hook_module` と同じくバイトコードの生成を抑える）。`implement_in_progress` を呼び出しを記録するモックで差し替え、フィクスチャに対して `active_candidates` を呼ぶ。ジャーナルの mtime が古いとモックは呼ばれず、候補は除外される。mtime が新しいとモックが呼ばれる。
- [ ] TS4（AC4）: サブプロセスのテスト。(a) プロセスの cwd が空の一時ディレクトリで、ペイロードが `{"cwd": <フィクスチャのルート>}` のとき、フィーチャー名を示して exit 2。(b) cwd を持たないペイロードで、プロセスの cwd がフィクスチャのルートのとき exit 2。(c) ペイロードが `{"cwd": 123}` で、プロセスの cwd がフィクスチャのルートのとき、Traceback を出さず exit 0。
- [ ] TS5（AC5）: モジュールを読み込む `read_journal` のユニットテスト。親ディレクトリが存在しないパスは None を返す。`journal.jsonl` を持たない既存のディレクトリは `{}` を返す。ジャーナルのパス自体がディレクトリ（open で OSError）のときは None を返す。
- [ ] TS6（AC6）: フックのソースに対する AST のテスト。レイアウトのリテラルはモジュールレベルの定数代入 1 か所にだけ現れ、`find_worktrees_root` はその定数名を参照する。docstring の文章は検査から外す。
- [ ] TS7（AC7、AC8）: 既存の `tests/test_queue_stop_guard.py` のスイート全体（`TestQueueStopGuardRealLayoutAncestorWalk`（8 階層の深さのサブディレクトリ）、`TestQueueStopGuardFailOpen`、`TestQueueStopGuardStdlibOnly` を含む）が、追加を除き変更なしで、`python3 -m unittest discover -s tests` のもとで通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 列挙ルート | `find_worktrees_root` が見つける、`.claude/worktrees/em-workflow` サブディレクトリを持つディレクトリ |
| fail-open | 想定外の状態で、何も出力せず exit 0 で終わり、セッションを止めないこと |

## 14. 確認事項

### 14.1 確認済み事項
- [x] 遅延列挙（`active_candidates` のジェネレーター化）を扱うか: 扱わない。評価順の入れ替えだけを行う（reorder_only）。

### 14.2 未確認・保留事項
次の前提をおいている。

- [ ] a1: $HOME を空でない絶対パスとして決められないときは、$HOME の境界を適用せず、探索はこれまでどおりに動く。
- [ ] a2: $HOME との比較は、シンボリックリンクを解決せず、絶対パスの文字列をパスの要素ごとに比べて行う。シンボリックリンクを経由してだけ $HOME に至る cwd は、$HOME の外として扱う。
- [ ] a3: 遅延列挙（`active_candidates` のジェネレーター化、指摘 5cd04c078b057691 の要因 a）は対象外とする。
- [ ] a4: 指摘 5cd04c078b057691 の重複 identity の要因は変更不要とする。ベースリビジョンの `select_owned_unique_matches`（`queue_stop_guard.py` 734-790 行、`active_candidates` から呼ばれる）が、ファイルを読む前に重複 identity を落としている。
- [ ] a5: 所有判定と曖昧さの拒否（round 1 の high 指摘）、および `queue_launch_guard.py`・`queue_failure_net.py`・`queue_taskstop_net.py` のパス解決は対象外とする。

## 15. 参考資料

- SPEC.md: `feature-docs/stopguard-medium-findings/SPEC.md`
