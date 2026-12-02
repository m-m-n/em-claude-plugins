---
title: "batch-nonterminal-turn-result"
created_date: 2026-12-03
status: draft
---

# batch-nonterminal-turn-result - 要件定義書

## 1. 概要

### 1.1 背景
`--batch` 実行では、非終端ターン（停止条件 5 の待機、implement の launch、I.2.a に再入して終わる wake）が claude-batch 呼び出しの最後のターンになると、最後のメッセージが 8 キースキーマで拒否され、exit 1 になる。

### 1.2 目的
非終端ターンが claude-batch 呼び出しの最後のターンになっても exit 1 にならないようにする。消費側は既存の値（state `phase_done`）のまま結果を受け取り、同じ feature で再起動して続きを進められるようにする。

### 1.3 スコープ
- 非終端ターンの最後のメッセージを、references/batch-terminal-line.md が定める 8 キーの構造化結果（state `phase_done`）にする（F01）。
- batch-terminal-line.md、batch-mode.md、implement-phase.md、develop SKILL.md の該当箇所を更新する（F02-F04）。
- implement の途中への develop の再起動で、journal の最後のイベントが `launched` のタスクを I.2.b step 1 の reconcile に通す（F05）。
- 回帰テストの追加と、既存テストの更新（F06、F07）。

スコープ外:
- ターンの途中（最後のメッセージを出す前）で打ち切られた走行で結果が無いこと（14.2 の A1）。
- loop-develop と claude-batch への書き込み。プラグインの version の変更。

## 2. ビジネス要件

### 2.1 ビジネス目標
`--batch` 実行で、非終端ターン（停止条件 5 の待機、implement の launch、I.2.a に再入して終わる wake）が claude-batch 呼び出しの最後のターンになっても、8 キースキーマで拒否されて exit 1 にならないようにする。消費側は既存の値（state `phase_done`）のまま結果を受け取り、同じ feature で再起動して続きを進められる。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| 消費側（claude-batch） | `--batch` 実行の最後の assistant メッセージを構造化結果として読み、state に応じて再起動する |

### 2.3 期待される効果
- 非終端ターンで終わった claude-batch 呼び出しが exit 1 にならない。
- 消費側が同じ feature で再起動し、implement の続きを進められる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | 非終端ターンで終わった呼び出しの結果を受け取る | 消費側（claude-batch） | — |
| UC02 | implement の途中から develop を再起動する | 消費側（claude-batch） | — |

### 3.2 ユースケース詳細

#### UC01: 非終端ターンで終わった呼び出しの結果を受け取る

**アクター**: 消費側（claude-batch）

**事前条件**:
- `--batch` 実行で、非終端ターン（wait / launch / wake）が claude-batch 呼び出しの最後のターンになった。

**基本フロー**:
1. em-workflow が非終端ターンの最後の assistant メッセージとして、state `phase_done` の 8 キー結果を出す。
2. 消費側が結果を受け取る。
3. 消費側が同じ feature をパス引数にして再起動する（タスク記述は渡さない）。

**代替フロー**:
- ターンの途中（最後のメッセージを出す前）で打ち切られた場合は結果が無く、従来どおり異常終了として扱う（スコープ外）。

**事後条件**:
- 呼び出しは exit 1 にならず、同じ feature の走行が再開される。

#### UC02: implement の途中から develop を再起動する

**アクター**: 消費側（claude-batch）

**事前条件**:
- implement の途中で、journal の最後のイベントが `launched` のタスクが 1 つ以上ある。

**基本フロー**:
1. develop が新しいプロセスで再起動され、Step I.1 から I.2.a へ進む。
2. ターンを終える前に、`launched` のタスクに I.2.b step 1 の reconcile（not-live check から Residual まで）を走らせる。
3. reconcile の結果に応じて次へ進む。

**代替フロー**:
- reconcile で failed（`orphaned` / `stale-launched`）になったタスクは I.2.c に進む（batch では `implement.failed-task` の 1 回の自動 retry）。
- Residual になった場合は、既存の gate-rejected の終端に進む。

**事後条件**:
- 現在のプロセスに implementer の Task() が 1 つも outstanding でない状態で、完了通知を待ってターンを終えることはない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| F01 (FR1) | 非終端ターンの最後のメッセージを phase_done の 8 キー結果にする | wait / launch / wake の 3 つの非終端ターンの最後のメッセージを、マーカー行ではなく phase_done の 8 キー結果にする | — |
| F02 (FR2) | phase_done の意味を広げる（batch-terminal-line.md の Field values） | phase_done が `--once` の 1 フェーズ境界と、非終端ターンの終わりの 2 つを表すようにする | — |
| F03 (FR3) | 「待機ターンは結果を出さない」規則と、メッセージ形が重ならない規則の置き換え | batch-terminal-line.md と batch-mode.md の該当規則を F01 に合わせて書き換える | — |
| F04 (FR4) | フェーズプロトコルとスキルの配線を更新する | implement-phase.md と develop SKILL.md の該当箇所を F01 の結果に向け直す | — |
| F05 (FR5) | 新しいプロセスで implement を再開したとき、launched のまま残ったタスクを reconcile する（変更） | 再起動時、`launched` のタスクにターンを終える前に I.2.b step 1 の reconcile を走らせる | — |
| F06 (FR6) | 再発を検出する回帰テスト | wait / launch / wake の結果が検査に通り、旧マーカー行が拒否されることを tests/ で確かめる | — |
| F07 (FR7) | 固定済みテストの更新と、文書規則のテスト | 旧規則を固定している既存テストを新しい規則に更新し、F05 の規則を固定するテストを加える | — |

### 4.2 機能詳細

#### F01: 非終端ターンの最後のメッセージを phase_done の 8 キー結果にする

**説明**: `--batch` 実行では、非終端ターンの最後の assistant メッセージを、references/batch-terminal-line.md が定める 8 キーの構造化結果だけにする。

**入力**:
- 該当なし

**出力**:
- 非終端ターンの最後の assistant メッセージ: 8 キーの構造化結果

**ビジネスルール**:
- 対象のターンは次の 3 つ。
    - 停止条件 5 の待機ターン（(a) 起動・補充の直後、(b) failed 後のドレイン中の 2 形とも）
    - implement の launch ターン（I.2.a のターン終了）
    - step 5 で I.2.a に再入してターンを終える wake ターン
- 値は次のとおり。
    - state は `"phase_done"`
    - reason は `"none"`
    - step はそのターンで実行中の workflow.yaml の step（implement）
    - detail は空でなく、非終端点（wait / launch / wake）と、走行がフェーズの途中であることを示す
    - pr_url と resume_conditions は `""`
    - feature と branch は既存の導出規則のまま
- マーカー行 `EM_WORKFLOW_PROGRESS: phase=<step> point=<point>` は出さない。
- step 5 で全タスクが merged になり I.3 へ進む wake はターンを終えないので、対象外のまま変えない。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| detail | 既存規則（監査項目を全文で運ぶ、64 KiB を超えたら結果を出さない fail-closed）を、`--once` の phase_done と同じく変えずに適用する（14.2 の A3） | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 結果なし | ターンの途中（最後のメッセージを出す前）で打ち切られた | 従来どおり異常終了として扱う（スコープ外、14.2 の A1） |

#### F02: phase_done の意味を広げる（batch-terminal-line.md の Field values）

**説明**: batch-terminal-line.md の `## Field values` で、`state` `phase_done` が表すものを 2 つにする。`--once` の 1 フェーズ境界と、F01 の非終端ターンの終わり。

**入力**:
- 該当なし

**出力**:
- 該当なし

**ビジネスルール**:
- 次は変えない。
    - 消費側の振る舞い（同じ feature をパス引数にして再起動し、タスク記述は渡さない）
    - phase_done の条件（reason は none、detail は空でない、resume_conditions は空）
    - state の 3 値
    - reason の値の集合
    - Consumer constraints

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 該当なし | — | — |

#### F03: 「待機ターンは結果を出さない」規則と、メッセージ形が重ならない規則の置き換え

**説明**: 次の 3 か所を F01 に合わせて書き換える。

**入力**:
- 該当なし

**出力**:
- 該当なし

**ビジネスルール**:
1. batch-terminal-line.md の `## No result on a wait turn` は、非終端ターンが F01 の phase_done 結果を出すという内容にし、見出しも内容に合わせて改める。
2. 同じ文書の `## Stop point coverage` の Scope 文で、非終端ターンの終わりを `--once` 境界と並ぶ停止ではない phase_done として扱う。Fallback（unmapped_stop）が適用されないことは保つ。
3. batch-mode.md の `## Batch quiet output` の **Non-terminal turns**、**The marker line**、メッセージ形が重ならない段落を、「非終端ターンは batch-terminal-line.md が非終端ターン用に定める結果だけを出す」という内容に置き換える。
- batch-mode.md の `## Structured result` が挙げる場面にも非終端ターンを加える。
- batch-mode.md は形式も値も書き写さず、引用だけにする（結果のキー引用形、phase_done、reason code、no-step が batch-mode.md 全体に含まれないという既存の不変条件を保つ）。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 該当なし | — | — |

#### F04: フェーズプロトコルとスキルの配線を更新する

**説明**: 次の箇所を F01 の結果に向け直す。

**入力**:
- 該当なし

**出力**:
- 該当なし

**ビジネスルール**:
- implement-phase.md
    - I.2.a の **End the turn**（`--batch` では最後のメッセージをマーカー行にするという文）
    - I.2.b の **Batch mode** 段落
- develop SKILL.md の次の 4 か所
    - 停止条件 5 の後の batch 注記
    - 「`--once` のフェーズ境界」の **非境界** 注記
    - 「バッチ構造化結果」の「非終端のマーカー行とは別物である」の文と「終端状態に達していない場合は、構造化結果を出力しない」の段落
    - cap 到達走行の段落にある「構造化結果は 1 走行につき 1 件出力し」の文（非終端ターンの phase_done 結果と矛盾しない形にする。例えば、終端の結果が 1 走行につき 1 件、という形）
- SKILL.md は「いつ出すか」だけを書き、形式と値は batch-terminal-line.md を引用する。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 該当なし | — | — |

#### F05: 新しいプロセスで implement を再開したとき、launched のまま残ったタスクを reconcile する（変更）

**説明**: 現行の挙動を確かめた結果、この要件は変更になる。

現行では、implement の途中から develop を再び起動すると、Step I.1 から I.2.a へ進む。I.2.a は journal の最後のイベントが `launched` のタスクを常に in-flight として数え、空きスロットに未起動タスクだけを起動してターンを終える（implement-phase.md:311-319, 340-342, 734-737）。孤立したタスクを見つける I.2.b step 1 の reconcile（not-live check、Recovery、Orphan recovery、Same-session extension、Residual）は、implementer の Task() が返ったときの wake でしか走らない。Resume 段落も、分類の導き直しを「that first post-resume wake」に置いている（implement-phase.md:739-743, 1704-1715）。そのため、再起動後の I.2.a が何も起動しない場合（merged でないタスクがすべて `launched` の場合や、`launched` が 6 件でスロットが埋まっている場合）は、現在のプロセスに outstanding な Task() が 1 つも無いままターンが終わる。wake は来ず、I.2.b に届かない。

**入力**:
- 該当なし

**出力**:
- 該当なし

**ビジネスルール**:
- implement の途中への develop の再起動で、journal の最後のイベントが `launched` のタスクが 1 つ以上あるときは、ターンを終える前に、そのタスクに I.2.b step 1 の reconcile（not-live check から Residual まで、既存の手順のまま）を走らせる。
- 現在のプロセスに implementer の Task() が 1 つも outstanding でない状態で、完了通知を待ってターンを終えることはしない。
- reconcile で failed（`orphaned` / `stale-launched`）になったタスクは I.2.c に進む（batch では `implement.failed-task` の 1 回の自動 retry）。
- Residual になった場合は、既存の gate-rejected の終端に進む。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| reconcile で failed | `orphaned` / `stale-launched` | I.2.c に進む（batch では `implement.failed-task` の 1 回の自動 retry） |
| Residual | reconcile が Residual に至った | 既存の gate-rejected の終端に進む |

#### F06: 再発を検出する回帰テスト

**説明**: tests/ にテストを置く。

**入力**:
- wait / launch / wake の 3 点それぞれについて、SSOT が定める非終端ターンの最後のメッセージ（batch-terminal-line.md から読むか、SSOT に結び付けた値で組み立てる）

**出力**:
- 検査の合否

**ビジネスルール**:
- 各点の結果を次の 3 つの検査にかけ、受け入れられることを確かめる。
    1. 8 キーの形（キーの集合と順序、ちょうど 8 物理行、すべて二重引用符の文字列）
    2. SSOT の値の集合（state / step / reason）
    3. Consumer constraints 1-5 と、em-workflow 自身の出力側の拒否規則
- 同じ検査に旧マーカー行 `EM_WORKFLOW_PROGRESS: phase=implement point=<point>` を各点ごとにかけ、拒否されることも確かめる。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 該当なし | — | — |

#### F07: 固定済みテストの更新と、文書規則のテスト

**説明**: 旧規則を固定している既存テストを更新し、F05 の規則を固定するテストを加える。

**入力**:
- 該当なし

**出力**:
- 該当なし

**ビジネスルール**:
- マーカー行、メッセージ形が重ならないこと、「待機ターンは結果を出さない」、「別物」、「1 走行につき 1 件」を固定している既存テストを、F01-F04 の新しい規則を固定する形に更新する。
- negative proof と non-vacuity の対は保つ。
- F05 の規則（launched のタスクが残る再起動では、ターンを終える前に I.2.b step 1 の reconcile を走らせる。outstanding な呼び出しが無いまま通知待ちでターンを終えない）が implement-phase.md に書かれていることを固定するテストを、negative proof 付きで加える。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| 該当なし | — | — |

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 該当なし | — | — |

## 5. 非機能要件

### 5.1 パフォーマンス要件
- レスポンスタイム: 該当なし
- スループット: 該当なし
- 同時接続数: 該当なし

### 5.2 セキュリティ要件
- 認証: 該当なし
- 認可: 該当なし
- データ保護: 該当なし
- 入力検証: 該当なし

### 5.3 可用性要件
- 稼働率: 該当なし
- 障害復旧時間: 該当なし

### 5.4 保守性要件
- ログ出力: 該当なし
- 監視: 該当なし
- ドキュメント: SSOT の所有関係を保つ。結果の形式と値は batch-terminal-line.md だけが持ち、batch-mode.md と SKILL.md は引用するだけで書き写さない（NFR4）。
- テスト: テストは test/README.md の規則に従う（unittest、tests/test_*.py、サードパーティの import は既存の test_structured_result_conformance.py の名前付き例外である PyYAML の範囲まで）。`python3 -m unittest discover -s tests` が通る（NFR6）。

### 5.5 互換性要件
- 終端ターンの構造化結果は変えない。キーの集合と順序、エスケープ、state / step / reason の値の集合、detail / resume_conditions の規則、Consumer constraints、Stop point coverage 表の行と code が対象（NFR1）。
- state に新しい値を足さず、reason に新しい code も足さない（NFR2）。
- 対話モードの出力は変えない（NFR3）。
- ブラウザサポート: 該当なし
- APIバージョン: 該当なし

## 6. UI/UX要件

### 6.1 画面設計要件
該当なし（UI なし。デザインステップは skip）

### 6.2 画面遷移
該当なし

### 6.3 レスポンシブ対応
該当なし

## 7. データ要件

### 7.1 データモデル概要
該当なし

### 7.2 データ項目
非終端ターンの結果の値（F01）:

| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 非終端ターンの結果 | state | 文字列 | ○ | `"phase_done"` |
| 非終端ターンの結果 | reason | 文字列 | ○ | `"none"` |
| 非終端ターンの結果 | step | 文字列 | ○ | そのターンで実行中の workflow.yaml の step（implement） |
| 非終端ターンの結果 | detail | 文字列 | ○ | 空でない。非終端点（wait / launch / wake）と、走行がフェーズの途中であることを示す |
| 非終端ターンの結果 | pr_url | 文字列 | ○ | `""` |
| 非終端ターンの結果 | resume_conditions | 文字列 | ○ | `""` |
| 非終端ターンの結果 | feature | 文字列 | ○ | 既存の導出規則のまま |
| 非終端ターンの結果 | branch | 文字列 | ○ | 既存の導出規則のまま |

### 7.3 データ保持期間
該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| claude-batch（消費側） | claude-batch 呼び出しの最後の assistant メッセージを読む | 8 キーの構造化結果 |

### 8.2 API仕様要件
結果の形式と値は references/batch-terminal-line.md が定める。

## 9. 制約条件

### 9.1 技術的制約
- loop-develop と claude-batch には書き込まない。プラグインの version は変えない（NFR5）。
- 結果の形式と値は batch-terminal-line.md だけが持つ（NFR4）。

### 9.2 ビジネス上の制約
- 該当なし

### 9.3 スケジュール制約
- 該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/batch-nonterminal-turn-result/**`
- `test-docs/batch-nonterminal-turn-result/**`

`feature-docs/batch-nonterminal-turn-result/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/batch-nonterminal-turn-result/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/batch-nonterminal-turn-result/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 該当なし（仮定は 14.2 に記載） | — | — |

### 10.2 ビジネスリスク
| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| 該当なし | — | — | — |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1（FR1, FR6）: wait / launch / wake のそれぞれについて、非終端ターンの最後のメッセージとして定めたものが 8 キーの形、SSOT の値の集合、Consumer constraints の検査に通る。値は state `"phase_done"`、reason `"none"`、step `"implement"`、detail は空でなく該当する点を示す、pr_url と resume_conditions は `""`。
- [ ] AC2（FR6）: 旧マーカー行 `EM_WORKFLOW_PROGRESS: phase=implement point=<wait|launch|wake>` は、3 点のどれでも AC1 と同じ検査で拒否される。
- [ ] AC3（FR3, FR4）: em-workflow の文書のどこにも、マーカー行をターンの最後のメッセージとして定める記述が残っていない。batch-mode.md、implement-phase.md、develop SKILL.md は、3 つの非終端ターンを batch-terminal-line.md の結果に向けている。batch-mode.md 全体に結果の語彙が含まれないことを確かめる既存テストは通る。
- [ ] AC4（FR2, FR3, FR4, FR7）: 次の文が FR1 と矛盾しない内容に更新されている。「待機ターンは結果を出さない」、メッセージ形が重ならない、「別物」、「終端状態に達していない場合は出さない」、「1 走行につき 1 件」、Stop point coverage の Scope、phase_done の定義。それらを固定するテストは、新しい内容を固定している。
- [ ] AC5（FR5, FR7）: implement-phase.md に次の 2 点が書かれていて、テストで固定されている。journal の最後のイベントが `launched` のタスクが残る develop の再起動では、ターンを終える前に I.2.b step 1 の reconcile を走らせること。implementer の Task() が outstanding でないまま通知待ちでターンを終えないこと。この記述が欠けた文書をテストが拒否すること（negative proof）も確かめる。
- [ ] AC6（NFR1, NFR2）: 終端結果に関する既存テスト（tests/test_batch_stop_contract.py、tests/test_structured_result_conformance.py）が通る。state は 3 値のまま、reason code の集合も変わっていない。
- [ ] AC7（NFR6）: `python3 -m unittest discover -s tests` が通る。

### 11.2 KPI
| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| 該当なし | — | — |

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: wait / launch / wake の 3 点ごとに、SSOT から得た非終端の結果を、生テキストの形検査（既存の `_well_formed_violations` 相当）、strict な YAML load、SSOT の値の集合の検査、Consumer constraints 1-5 にかけ、どれにも違反しないことを確かめる（TS-1）。
- [ ] 異常系: 3 点それぞれの旧マーカー行を TS-1 と同じ検査にかけ、違反が報告されることを確かめる。TS-1 の値と比べて、拒否の理由が形にあることで non-vacuity を示す（TS-2）。
- [ ] 文書規則: batch-mode.md、implement-phase.md、develop SKILL.md の 3 つの非終端ターンの箇所が、batch-terminal-line.md を引用していて、マーカー行の接頭辞をメッセージとして定めていないことを、文書を読むテストで確かめる。偽造した文書を使った negative proof を付ける（TS-3）。
- [ ] 文書規則: AC4 に挙げた文を固定する既存テストを更新して、新しい文言を固定する。旧文言（「1 走行につき 1 件出力し」の無条件形、「マーカー行とは別物」、`disjoint`、`no result` の待機ターン規則）が残る偽造文書を拒否することを確かめる（TS-4）。
- [ ] 文書規則: implement-phase.md の再起動時の reconcile 規則があることを確かめるテストを置く。規則を欠いた偽造文書（Resume 段落が「first post-resume wake」だけに頼る現行の形）を拒否する negative proof を付ける（TS-5）。
- [ ] 回帰: スイート全体を `python3 -m unittest discover -s tests` で実行する（TS-6）。
- [ ] 境界値: 該当なし
- [ ] セキュリティ: 該当なし
- [ ] パフォーマンス: 該当なし

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 非終端ターン | `--batch` 実行で走行を終えないターン。停止条件 5 の待機ターン（wait）、implement の launch ターン（launch）、step 5 で I.2.a に再入してターンを終える wake ターン（wake）の 3 つ |
| phase_done | batch-terminal-line.md が定める state の値の 1 つ。本要件後は `--once` の 1 フェーズ境界と、非終端ターンの終わりを表す |
| マーカー行 | 旧来の非終端ターンの最後のメッセージ `EM_WORKFLOW_PROGRESS: phase=<step> point=<point>` |
| 消費側 | claude-batch。claude-batch 呼び出しの最後の assistant メッセージを構造化結果として読む |
| reconcile | implement-phase.md の I.2.b step 1 の手順（not-live check、Recovery、Orphan recovery、Same-session extension、Residual） |

## 14. 確認事項

### 14.1 確認済み事項
- [x] 該当なし（batch 実行のため、ユーザーとの対話で確認した事項は無い）

### 14.2 未確認・保留事項
batch 実行で仮定として記録した事項。

- [ ] A-direction（影響度: 高）: 方向は phase_done_on_nonterminal とする。batch-codex-consultation で解決し、batch policy により仮定として記録する。マーカー行を置き換え、非終端ターンの最後のメッセージを phase_done の 8 キー結果にする。あわせて、再起動時に launched のまま残ったタスクを I.2.b の reconcile に通す（FR5）。終端結果、state / reason の値の集合、対話モードの出力は変えない。
- [ ] A1（影響度: 中）: ターンの途中（最後のメッセージを出す前）で打ち切られた走行で結果が無いことは、従来どおり異常終了として扱い、スコープ外とする。batch-terminal-line.md の `## Purpose` の「a crash or a truncated turn produces no result」はこの場合を指すものとして残す。
- [ ] A2（影響度: 高）: 消費側（claude-batch のスキーマ検査）が読むのは、claude-batch 呼び出しの最後の assistant メッセージだけ。打ち切られなかった走行で非終端ターンが途中に出す phase_done 結果は、最終結果として読まれない。
- [ ] A3（影響度: 中）: detail の既存規則（監査項目を全文で運ぶ、64 KiB を超えたら結果を出さない fail-closed）は、非終端ターンの phase_done 結果にも、`--once` の phase_done と同じように変えずに適用する。
- [ ] A4（影響度: 中）: batch 走行では、バックグラウンドの implementer が動いている間、非終端ターンを挟んでも claude-batch のセッションは続く。打ち切られたプロセスの implementer は、プロセスと一緒に終わる。
- [ ] A5（影響度: 低）: loop-develop と claude-batch には書き込まず、プラグインの version も触らない。
- [ ] A6（影響度: 低）: 対話モードの出力は変えない。

## 15. 参考資料

- references/batch-terminal-line.md: 構造化結果の形式と値の SSOT
- batch-mode.md: Batch quiet output、Structured result
- implement-phase.md: I.2.a、I.2.b、Resume
- develop SKILL.md: 停止条件 5、`--once` のフェーズ境界、バッチ構造化結果
