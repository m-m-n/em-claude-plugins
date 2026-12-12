---
title: "implement-queue-state-script"
created_date: 2026-12-12
status: draft
---

# implement-queue-state-script - 要件定義書

## 1. 概要

### 1.1 背景
implement フェーズのタスク状態の判定（journal の最後の event、workflow.yaml の status、routeback_failed_journal_line の照合）は、implement-phase.md の散文の規則として書かれており、orchestrator が毎ターン手で突き合わせている。

### 1.2 目的
- implement フェーズのタスク状態の判定を 1 本のスクリプトに移し、orchestrator が散文の規則を毎ターン手で突き合わせなくて済むようにする。
- hook（queue_stop_guard.py）とスクリプトが同じ判定コードを通るようにする。

### 1.3 スコープ
対象:
- `em-workflow/scripts/queue-state.py` の追加（FR1〜FR6）
- `em-workflow/hooks/` 配下の共通モジュールへのパーサーと判定の移動、queue_stop_guard.py からの利用（FR7）
- implement-phase.md の該当区間の置き換えと、それを参照する箇所の参照先の更新（FR8）

対象外:
- 状態の書き込み
- orphan の回復

## 2. ビジネス要件

### 2.1 ビジネス目標
- implement フェーズのタスク状態の判定を 1 本のスクリプトに移し、orchestrator が散文の規則を毎ターン手で突き合わせなくて済むようにする。
- hook（queue_stop_guard.py）とスクリプトが同じ判定コードを通るようにする。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| orchestrator | implement フェーズでスクリプトを呼び、出力を読んで次の動作を決める |
| hook（queue_stop_guard.py） | 共通モジュールの判定を使う |

### 2.3 期待される効果
- orchestrator が散文の規則を毎ターン手で突き合わせなくて済む。
- hook とスクリプトの判定が同じコードを通る。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | タスク状態をスクリプトで得る | orchestrator | 高 |
| UC02 | hook が共通モジュールで判定する | queue_stop_guard.py | 高 |

### 3.2 ユースケース詳細

#### UC01: タスク状態をスクリプトで得る

**アクター**: orchestrator

**事前条件**:
- `P/.claude/worktrees/em-workflow/F/journal.jsonl` のディレクトリと `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml` がある。

**基本フロー**:
1. orchestrator が `em-workflow/scripts/queue-state.py --feature F --project-root P` を、必要な任意引数（`--residual`、`--unresolved-liveness T`、`--unreceivable T`、`--batch`、`--retry-consumed T`）を付けて呼ぶ。
2. スクリプトが journal と workflow.yaml を読み、tasks・selectable・routeback・resume_route・failure_policy を持つ JSON を標準出力に出す。
3. orchestrator が出力を読み、implement-phase.md の記述に従って次の動作を決める。

**代替フロー**:
- workflow.yaml が読めない、journal のディレクトリが無い、タスク ID の形をしていない引数がある → 0 以外で終了し、stderr に理由を出す。
- journal ファイルだけが無い → 全タスクを event 無しとして扱う。

**事後条件**:
- ファイルは書かれず、git も実行されていない。

#### UC02: hook が共通モジュールで判定する

**アクター**: queue_stop_guard.py

**事前条件**:
- 共通モジュールが `em-workflow/hooks/` 配下にある。

**基本フロー**:
1. hook が共通モジュールを importlib でファイルパスから読み込む。
2. hook が共通モジュールのパーサーと判定を使って判定する。

**代替フロー**:
- 共通モジュールが読めない → hook は exit 0。

**事後条件**:
- hook の判定結果は変更前と同じ。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | queue-state スクリプト | journal と workflow.yaml を読み、状態の JSON を標準出力に出す | 高 |
| FR2 | タスクごとの state | 各タスクの state を判定表で決める | 高 |
| FR3 | selectable | 起動できるタスクを最大 6 件並べる | 高 |
| FR4 | routeback | route back の可否・blockers・reset_set・journal_lines を出す | 高 |
| FR5 | resume_route | 再開時の分岐を 1 つ出す | 高 |
| FR6 | failure_policy | failed タスクごとの retry_allowed・retry_mode・failed_kind を出す | 高 |
| FR7 | 共通モジュール | パーサーと判定を hook と共通のモジュールに移す | 高 |
| FR8 | 散文の置き換え | implement-phase.md の該当区間をスクリプトの呼び出しと出力の読み方に置き換える | 高 |

### 4.2 機能詳細

#### FR1: queue-state スクリプト

**説明**: `em-workflow/scripts/queue-state.py --feature F --project-root P` は、`P/.claude/worktrees/em-workflow/F/journal.jsonl` と `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml` を読み、tasks（タスクごとの state）・selectable・routeback・resume_route・failure_policy を持つ JSON を標準出力に出す。

**入力**:
- `--feature F`: 文字列 - フィーチャー名
- `--project-root P`: パス - プロジェクトのルート
- `--residual`: フラグ（任意） - FR5 参照
- `--unresolved-liveness T`: タスク ID（任意、繰り返し可） - FR5 参照
- `--unreceivable T`: タスク ID（任意、繰り返し可） - FR5 参照
- `--batch`: フラグ（任意） - FR6 参照
- `--retry-consumed T`: タスク ID（任意） - FR6 参照

**出力**:
- `tasks`: タスクごとの state
- `selectable`: 配列 - FR3
- `routeback`: オブジェクト - FR4
- `resume_route`: 文字列 - FR5
- `failure_policy`: タスクごとの retry_allowed・retry_mode・failed_kind と、abort 時の phase 全体の値 - FR6

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| workflow.yaml が読めない | workflow.yaml が読めない | 0 以外で終了し、stderr に理由を出す |
| journal のディレクトリが無い | journal のディレクトリが無い | 0 以外で終了し、stderr に理由を出す |
| 不正な引数 | タスク ID の形をしていない引数がある | 0 以外で終了する |
| journal ファイルが無い | ディレクトリはあり、journal ファイルだけが無い | エラーにせず、全タスクを event 無しとして扱う |

#### FR2: タスクごとの state

**説明**: 各タスクの state を `unlaunched` / `in_flight` / `merged` / `failed` / `unrecorded_merged` のどれかで出す。

**ビジネスルール**（判定表）:
| journal の最後の event | workflow.yaml の status | その他の条件 | state |
|---|---|---|---|
| launched | 問わない | - | in_flight |
| merged | merged | - | merged |
| merged | pending / in_progress | - | unrecorded_merged |
| merged | failed | - | failed |
| failed | pending | 物理行が routeback_failed_journal_line と一致 | unlaunched |
| failed | 上記以外 | - | failed |
| 無し | merged | - | merged |
| 無し | failed | - | failed |
| 無し | 上記以外 | - | unlaunched |

- journal の行の数え方: CR、空行、壊れた行、未知の event、不正なタスク ID も行数に数えるが event にはならない。末尾に LF の無い最後の行も 1 行と数える。

#### FR3: selectable

**説明**: `selectable[]` は state が unlaunched のタスクを ID の昇順に並べ、先頭 min(6 - in_flight 件数, 件数) 件を取る（最大 6 件）。

**ビジネスルール**:
- state が failed のタスクが 1 件でもあれば空にする。
- ID の昇順は数値の昇順（task0010 は task0009 の後）。

#### FR4: routeback

**説明**: `routeback` は `{admissible, blockers[], reset_set[], journal_lines{}}`。

**ビジネスルール**:
- `blockers[]` は次の 4 種類を、タスク ID と種類付きで並べる。
    - status merged
    - status in_progress
    - state in_flight
    - journal の最後の event が merged
- `admissible` は blockers が空のときだけ true。
- `reset_set[]` は state が failed のタスクと status が failed のタスクの和集合（ID の昇順）。
- `journal_lines{}` は reset_set のうち journal event があるタスクについて、最後の failed event の 1 始まりの物理行を正規形の数字文字列で持つ。

#### FR5: resume_route

**説明**: スクリプトは任意の CLI 引数 `--residual`、`--unresolved-liveness T`（繰り返し可）、`--unreceivable T`（繰り返し可）を受け取る。引数が無ければその事実は無いものとして扱う。`resume_route` は次のうち最初に当てはまる 1 つ。

**ビジネスルール**:
1. `--residual` がある、または `--unresolved-liveness` のタスクがある → `gate_rejected_terminal`
2. state が failed のタスク、または workflow.yaml の status が failed のタスク（journal の最後の event が launched で state が in_flight のものを含む）があり、`--unreceivable` で渡された in_flight タスクが無い → `failure_handling`
3. selectable が 1 件以上 → `launch`
4. `--unreceivable` で渡された in_flight タスクがあり、selectable が 0 件 → `stop_unreceivable`
5. 全タスクが merged → `phase_complete`
6. どれにも当てはまらない（現プロセスが完了通知を受け取れる in_flight タスクだけが残っている） → `none`

- in_flight でないタスクを `--unreceivable` で渡しても無視する。

#### FR6: failure_policy

**説明**: state が failed のタスクごとに `retry_allowed`・`retry_mode`・`failed_kind` を出す。abort 時の phase 全体の値も出す。

**ビジネスルール**:
- marker（`tasks.{T}.notes` が `report-name-write-rejected:` で始まる）が最優先で、`retry_allowed=false`・`failed_kind=decision`。
- `failed_kind`: marker が無く、journal の最後の event が failed で reason が `orphaned` か `stale-launched` なら `infra`、それ以外は `decision`。
- `retry_mode`: 最後の failed event の reason が `set-aside-failed` なら `clean`、それ以外は `same_worktree`。
- `retry_allowed`:
    - `--batch` が無いとき、marker の有無だけで決まる。
    - `--batch` があるときは、marker・`--retry-consumed T` で渡されたタスク・journal の最後の event が merged のタスク、のどれかなら false。
- phase 全体の値: reset_set と同じ和集合の全タスクが infra のときだけ `infra`、それ以外は `decision`。
- スクリプトは notes の自由文（retry-consumed 記録）を解釈しない。

#### FR7: 共通モジュール

**説明**: workflow.yaml と journal のパーサー（journal の reason の取り出しを含む）と、recycled carve-out を含むタスクごとの journal 状態判定を、`em-workflow/hooks/` 配下の共通モジュールに移す。queue_stop_guard.py と queue-state.py の両方がそれを使う。

**ビジネスルール**:
- queue_stop_guard.py は、移した関数・定数を同じ名前で引き続き公開する。
- hook の判定結果（status merged を除外しないことを含む）は変えない。

#### FR8: 散文の置き換え

**説明**: implement-phase.md の :344-453、:925-938、:1419-1476、:1623-1738、:1917-2014 を、スクリプトの呼び出し（orchestrator が渡す引数を含む）と出力の読み方に置き換える。

**ビジネスルール**:
- interactive の retry / route back / abort を AskUserQuestion で聞くことと、skip が無いことは散文に残す。
- 置き換えた段落を参照している他の箇所（implement-phase.md 内、workflow-schema.md の Readers、skills/develop/SKILL.md）の参照先を合わせる。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 対象外

### 5.2 セキュリティ要件
- 入力検証: タスク ID の形をしていない引数があれば 0 以外で終了する。

### 5.3 可用性要件
- NFR3: hook は fail-open のまま。共通モジュールが読めないときも exit 0。

### 5.4 保守性要件
- NFR1: 共通モジュールとスクリプトは Python stdlib だけを使う。queue_stop_guard.py の import は stdlib だけのままにする（共通モジュールは importlib でファイルパスから読み込む）。
- NFR2: 共通モジュールの読み込みでプラグイン配下に `__pycache__` を作らない（読み込みの間だけ `sys.dont_write_bytecode` を立てる）。
- NFR4: スクリプトは読むだけで、ファイルを書かず git も実行しない。

### 5.5 互換性要件
- NFR5: 判定の結果は今の散文と hook と同じにする。

## 6. UI/UX要件

対象外（UI は無い）。

## 7. データ要件

### 7.1 入力データ
| データ | パス |
|--------|------|
| journal | `P/.claude/worktrees/em-workflow/F/journal.jsonl` |
| workflow.yaml | `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml` |

### 7.2 データ項目
| エンティティ | 項目名 | 説明 |
|--------------|--------|------|
| workflow.yaml のタスク | status | pending / in_progress / failed / merged |
| workflow.yaml のタスク | routeback_failed_journal_line | FR2 の照合に使う物理行 |
| workflow.yaml のタスク | notes | スクリプトは marker の先頭一致だけを読む |
| journal の event | event | launched / merged / failed |
| journal の event | reason | failed_kind・retry_mode の判定に使う |

## 8. 外部連携

対象外。

## 9. 制約条件

### 9.1 技術的制約
- Python stdlib だけを使う（NFR1）。
- スクリプトはファイルを書かず、git も実行しない（NFR4）。
- hook は fail-open のまま（NFR3）。

### 9.2 ビジネス上の制約
- 判定の結果は今の散文と hook と同じにする（NFR5）。

### 9.3 スケジュール制約
- なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/implement-queue-state-script/**`
- `test-docs/implement-queue-state-script/**`

`feature-docs/implement-queue-state-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/implement-queue-state-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/implement-queue-state-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 置き換える範囲の文言を固定している既存の文書テストがある | 高 | 新しい記述を固定する形に書き換えるか、消す。そこで固定していた判定規則はスクリプトのケース表に移す（A10） |
| hook の既存テストが hook の名前空間から関数を呼んでいる | 中 | queue_stop_guard.py は移した関数・定数を同じ名前で公開する（FR7） |

### 10.2 ビジネスリスク
- なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `scripts/queue-state.py --feature F --project-root P` が JSON を返す。中身はタスクごとの state（unlaunched / in_flight / merged / failed / unrecorded_merged）、selectable[]（最大 6 件、ID の昇順）、routeback {admissible, blockers[], reset_set[], journal_lines{}}、resume_route、failure_policy（タスクごとの retry_allowed・retry_mode・failed_kind）。
- [ ] AC2: パーサーと判定を queue_stop_guard.py と共通のモジュールにし、hook とスクリプトの判定が同じコードを通る。
- [ ] AC3: 今の散文が定めるケース（recycled task id の 3 条件、launched は常に in_flight、route-back の可否、Resume の 5 分岐、failed_kind の判定と marker の優先）をテストのケース表にし、実装前に失敗することを確かめる。
- [ ] AC4: implement-phase.md の :344-453、:925-938、:1419-1476、:1623-1738、:1917-2014 が、スクリプトの呼び出しと出力の読み方に置き換わっている。AskUserQuestion の 3 択と skip が無いことは残っている。
- [ ] AC5: queue_stop_guard.py の変更後も、既存の hook テストが通る。

### 11.2 KPI
- なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] TS-1: 最後の event が failed、status pending、記録がその物理行 → unlaunched。記録が無い・null・正規形でない・違う行 → failed。status が pending 以外 → failed。
- [ ] TS-2: 最後の event が launched → status が pending / in_progress / failed / merged のどれでも in_flight。
- [ ] TS-3: journal が merged で status pending/in_progress → unrecorded_merged。merged で status merged → merged。merged で status failed → failed。
- [ ] TS-4: event が無く status merged → merged で、selectable に入らない。event が無く status failed → failed。event が無く status pending / in_progress → unlaunched。
- [ ] TS-5: selectable: in_flight が 4 件で unlaunched が 5 件 → 昇順の 2 件。failed が 1 件でもあれば空。task0010 は task0009 の後に並ぶ（数値の昇順）。
- [ ] TS-6: route-back: blocker の 4 種類それぞれが 1 件だけあるとき admissible=false で、blockers にその種類が出る。blocker が無いとき admissible=true。reset_set は state failed と status failed の和集合。journal_lines は event のある reset タスクだけを持つ。
- [ ] TS-7: resume_route の分岐 1〜5 と none を 1 ケースずつ。分岐 2 の条件と --unreceivable の in_flight が同時にある → stop_unreceivable。journal の最後の event が launched で status が failed のタスクだけがある → failure_handling。引数が無い → 分岐 1・4 は当てはまらない。
- [ ] TS-8: failed_kind: reason が orphaned / stale-launched → infra。それ以外の reason、set-aside-failed、最後の event が failed でない、event が無い → decision。infra の reason でも marker がある → decision で retry_allowed=false。phase 全体の値は、全件が infra のときだけ infra。
- [ ] TS-9: retry_mode: reason が set-aside-failed → clean、それ以外 → same_worktree。retry_allowed: --batch 無しでは marker だけで決まる。--batch ありでは --retry-consumed T、journal の merged、marker のどれかで false。
- [ ] TS-10: journal の行の数え方: CR、空行、壊れた行、未知の event、不正なタスク ID も行数に数えるが event にはならない。末尾に LF の無い最後の行も 1 行と数える。
- [ ] TS-11: journal ファイルが無くディレクトリがある → 全タスク unlaunched。workflow.yaml が読めない、または journal のディレクトリが無い → 0 以外で終了し、stderr に理由を出す。
- [ ] TS-12: hook とスクリプトに同じ fixture を流し、recycled の判定（unlaunched / failed / in_flight）が一致する。既存の hook テストが全部通る。
- [ ] TS-13: 置き換え後の implement-phase.md に、スクリプトの呼び出し、AskUserQuestion の retry / route back / abort、skip が無いことが書かれている。旧区間の判定文は残っていない。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| state | スクリプトが出すタスクごとの状態。unlaunched / in_flight / merged / failed / unrecorded_merged のどれか |
| status | workflow.yaml のタスクの status |
| marker | `tasks.{T}.notes` が `report-name-write-rejected:` で始まること |
| 物理行 | journal の 1 始まりの行番号。CR、空行、壊れた行なども数える |
| 共通モジュール | `em-workflow/hooks/` 配下に置く、パーサーと判定のモジュール |

## 14. 確認事項

### 14.1 確認済み事項
batch 実行のため、ユーザーとの対話で確認した事項は無い。batch で決めた事項は 14.3 の A6・A7・A8 に記す。

### 14.2 未確認・保留事項
- なし

### 14.3 前提
- A1: 共通モジュールは `em-workflow/hooks/` に置く（例: queue_state_core.py）。hook とスクリプトは merge_pr_allow.py と同じくファイルパスから読み込む。読み込みに失敗したら hook は exit 0。
- A2: hook には status merged の除外を足さない（記録済みの食い違いを残す）。orchestrator 専用の規則はスクリプト側で共通判定の上に重ねる。
- A3: journal が merged で status failed のタスクは state failed とする（Resume の散文に従い merged に戻さない）。
- A4: selectable は failed のタスクがあるあいだ空にする。
- A5: route-back の可否は journal と workflow.yaml だけで決める（git の ancestor 検証は使わない）。journal の merged が単独で止めるため、検証付きの merged はこれに含まれる。
- A6: batch の判断（requirement.resume-route-inputs = cli_facts）: 分岐 1・4 の事実は orchestrator が `--residual`、`--unresolved-liveness T`、`--unreceivable T` で渡す。引数が無ければ事実は無いものとして扱う。in_flight でないタスクを `--unreceivable` で渡しても無視する。どの分岐にも当てはまらないときは resume_route=none。
- A7: batch の判断（requirement.retry-consumed-record = pass_consumed）: orchestrator が `tasks.{T}.notes` の retry-consumed 記録と `batch.infra_resume.rounds` を読み、消費済みのタスクを `--retry-consumed T` で渡す。スクリプトは notes の自由文を解釈せず、記録の書式も変えない。スクリプトが notes から読むのは marker の先頭一致だけ。batch と interactive の区別は `--batch` で渡す。
- A8: batch の判断（design-step.recommendation = skip）: design step は飛ばす。
- A9: スクリプトは読むだけ。workflow.yaml が読めない、journal のディレクトリが無い、タスク ID の形をしていない引数がある、のどれかなら 0 以外で終了する。journal ファイルだけが無いときは全タスクを event 無しとして扱う。
- A10: 置き換える範囲の文言を固定している既存の文書テストは、新しい記述を固定する形に書き換えるか、消す。そこで固定していた判定規則はスクリプトのケース表に移す。hook の既存テストは変えずに通す。
- A11: plugin の version は手で上げない。

## 15. 参考資料

- implement-phase.md: 置き換え対象（:344-453、:925-938、:1419-1476、:1623-1738、:1917-2014）
- workflow-schema.md: Readers
- skills/develop/SKILL.md
- em-workflow/hooks/queue_stop_guard.py
- em-workflow/hooks/merge_pr_allow.py
