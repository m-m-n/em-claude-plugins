---
title: "implement-entry-script"
created_date: 2026-12-15
status: draft
---

# implement-entry-script - 要件定義書

## 1. 概要

### 1.1 背景
implement フェーズの入口判定（Step I.0 の項目 1・2・3・5）は、散文としてオーケストレーターが読んで行っている。

### 1.2 目的
- implement の入口判定（Step I.0 の項目 1・2・3・5）を、決定的に動くスクリプト `em-workflow/scripts/implement-entry.py` に移す。
- Step I.0 の散文を、スクリプトの呼び出しと結果ごとの扱い（route が protocol_error なら ABORT など）に縮める。
- 判定の結果（受け入れるか ABORT するか、Step I.2 を飛ばして I.3 に進むか、既存のゲート拒否の終端に進むか）は今の散文と変えない。

### 1.3 スコープ
- 対象: Step I.0 の項目 1・2・3・5 の判定、そのスクリプト化、Step I.0 の散文の書き換え、既存の doc-contract テストの書き換え、スクリプトのテストの追加。
- 対象外: Step I.0 の項目 4（MERGE_SCRIPT の解決と、信頼できる場所への fallback）。散文のまま残す。
- 画面・UI は無い。デザインステップは行わない。

## 2. ビジネス要件

### 2.1 ビジネス目標
- implement の入口判定を、決定的に動くスクリプトで行う。
- Step I.0 の散文を、スクリプトの呼び出しと結果ごとの扱いに縮める。
- 判定の結果は今の散文と変えない。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow のオーケストレーター | implement フェーズの Step I.0 でスクリプトを呼び、返った route と skip_to_i3 に従って進む |

### 2.3 期待される効果
- 入口判定が、commit 済みの事実と環境の確認結果だけから決定的に決まる。
- Step I.0 の散文が、呼び出しと結果ごとの扱いだけになる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | implement の入口を判定する | オーケストレーター | 高 |

### 3.2 ユースケース詳細

#### UC01: implement の入口を判定する

**アクター**: オーケストレーター

**事前条件**:
- integration worktree に `feature-docs/F/workflow.yaml` がある。

**基本フロー**:
1. オーケストレーターが Step I.0 で `python3 em-workflow/scripts/implement-entry.py --feature F --project-root P` を呼ぶ。
2. スクリプトが FR17 の順で判定し、`{route, skip_to_i3, reason}` の JSON を stdout に出す。
3. オーケストレーターが route と skip_to_i3 に従って進む。
    - skip_to_i3=true: Step I.1 を実行し、Step I.2 を飛ばして、同じターンで Step I.3 に進む。
    - mid_resume: Step I.1 → Step I.2.a の Resume reconcile に渡す。
    - Step A.6 からの復帰は rework の route として扱う。

**代替フロー**:
- route が protocol_error: reason を添えて ABORT する。
- 終了コードが 0 以外: ABORT する。
- route が all_merged で skip_to_i3=false: 既存のゲート拒否の終端に進み、タスクを名指しする。

**事後条件**:
- integration worktree のファイルと ref は変わっていない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 呼び出しと出力 | `--feature F --project-root P` で呼び、`{route, skip_to_i3, reason}` の JSON を 1 つ出す | 高 |
| FR2 | 参照するファイル | workflow.yaml、rework.yaml、journal、git だけを読む | 高 |
| FR3 | feature 名の検証 | F が `^[a-z0-9][a-z0-9-]*$` に完全一致するか確かめる | 高 |
| FR4 | workflow.yaml の前提（項目 1） | create-plan の完了、tasks、タスクの必須フィールドを確かめる | 高 |
| FR5 | task id の検証（項目 2） | tasks の全キーが `^task[0-9]+$` に完全一致するか確かめる | 高 |
| FR6 | git と flock の事前確認（項目 3） | `git merge-tree` の実行と flock の有無を確かめる | 高 |
| FR7 | implement の status | pending / in_progress / failed 以外は protocol_error | 高 |
| FR8 | fresh | pending で base_commit が無いか null | 高 |
| FR9 | spec_change | SPEC 変更の再入の 5 条件 | 高 |
| FR10 | SPEC 変更の履歴の確認 | first-parent の並びで workflow.yaml を変えた最初の commit を見る | 高 |
| FR11 | commit 値の形の確認 | commit 値を git に渡す前に形を確かめる | 高 |
| FR12 | all_merged | in_progress で全タスク merged | 高 |
| FR13 | mid_resume | in_flight か unrecorded_merged のタスクがある | 高 |
| FR14 | infra_resume | reconciled state が failed のタスクがある | 高 |
| FR15 | rework | status が pending のタスクがある | 高 |
| FR16 | protocol_error（どれにも当たらない場合） | FR8 から FR15 のどれにも当たらない | 高 |
| FR17 | 判定の順 | 決められた順で判定し、最初に当たったものを返す | 高 |
| FR18 | 実行時のエラー | 引数の誤りは終了コード 2、読み取りの失敗は終了コード 1 | 高 |
| FR19 | Step I.0 の書き換え | 項目 1・2・3・5 をスクリプトの呼び出しと結果ごとの扱いに置き換える | 高 |
| FR20 | 既存の doc-contract テストの書き換え | test ID を残して新しい散文を確かめる形にする | 高 |

### 4.2 機能詳細

#### FR1: 呼び出しと出力

**説明**: `python3 em-workflow/scripts/implement-entry.py --feature F --project-root P` で呼ぶ。引数は長い形だけを受け付け、省略形は受け付けない。判定できたときは終了コード 0 で、stdout に JSON オブジェクトを 1 つだけ出す。

**入力**:
- `--feature`: 文字列 - feature 名（F）
- `--project-root`: 文字列 - メインリポジトリのルート（P）

**出力**:
- `route`: 文字列 - fresh | rework | infra_resume | spec_change | mid_resume | all_merged | protocol_error のどれか
- `skip_to_i3`: 真偽値
- `reason`: 文字列 - 空でない

キーはこの 3 つだけ。

#### FR2: 参照するファイル

**説明**: 読むのは次のものだけ。
- workflow.yaml: `P/.claude/worktrees/em-workflow/F/integration/feature-docs/F/workflow.yaml`
- rework の記録: 同じ integration worktree の `feature-docs/F/phase-state/rework.yaml`
- journal: `P/.claude/worktrees/em-workflow/F/journal.jsonl`
- git: integration worktree の中で実行する。現在の tip は integration worktree の HEAD とする。

#### FR3: feature 名の検証

**説明**: パスを組み立てる前に、F が `^[a-z0-9][a-z0-9-]*$` に完全一致するか確かめる。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| `--feature` | `^[a-z0-9][a-z0-9-]*$` に完全一致 | route=protocol_error、skip_to_i3=false。reason にフィールド名と、JSON でエスケープした問題の値を入れる |

値は整形せず、それ以降の判定はしない。

#### FR4: workflow.yaml の前提（項目 1）

**説明**: workflow.yaml を読み、次を確かめる。
- create-plan が completed である。
- tasks が空でない。
- 全タスクに plan / files / skills / domains / complexity がある。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 前提の不足 | 上のどれかを満たさない | protocol_error。reason に欠けているもの（step、またはタスク ID とフィールド名）を書く |

#### FR5: task id の検証（項目 2）

**説明**: tasks の全キーが `^task[0-9]+$` に完全一致するか確かめる。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| tasks のキー | `^task[0-9]+$` に完全一致 | protocol_error。reason に JSON でエスケープした問題のキーを入れる。整形はしない |

#### FR6: git と flock の事前確認（項目 3）

**説明**: integration worktree で `git merge-tree --write-tree --name-only HEAD HEAD` を実行し、終了コード 0 になることを確かめる。flock が PATH 上で実行できることも確かめる。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| git の不足 | 上の git コマンドが終了コード 0 にならない | protocol_error。reason に git ≥ 2.40 を書く |
| flock の不足 | flock が PATH 上で実行できない | protocol_error。reason に flock を書く |

#### FR7: implement の status

**説明**: workflow[implement].status が pending、in_progress、failed なら次の判定へ進む。それ以外は protocol_error とし、reason に status を書く。failed は fresh でない入口として、FR9 以降の同じ条件で判定する。

#### FR8: fresh

**説明**: implement.status が pending で、workflow[implement].base_commit が無いか null なら、route=fresh、skip_to_i3=false。

#### FR9: spec_change

**説明**: 次の 5 条件がすべて成り立てば route=spec_change、skip_to_i3=true。
1. create-spec と create-plan が completed で、implement に base_commit と completed_at_commit がある。
2. rework.yaml の spec_change が consumed: true かつ replan_authorized: false。
3. completed_at_commit が recorded_at_commit の真の祖先（祖先で、同じ commit ではない）で、recorded_at_commit が現在の tip の祖先。
4. FR10 の履歴の確認が成り立つ。
5. tasks が空でなく、全タスクの status が merged。

**ビジネスルール**:
- 条件の 1 つでも成り立たないか、rework.yaml や spec_change が無ければ、SPEC 変更の再入ではないとして次の判定へ進む。
- implement が in_progress の再開も同じ事実で判定する。

#### FR10: SPEC 変更の履歴の確認

**説明**: integration ブランチの first-parent の並びで、recorded_at_commit の次（recorded_at_commit 自身は含まない）から現在の tip（含む）までを古い順に見て、workflow.yaml が first parent と違う最初の commit を探す。

**ビジネスルール**:
- その commit の workflow.yaml で implement.status が pending なら成り立つ。
- そのような commit が無いか、pending でなければ成り立たない（fail-closed）。

#### FR11: commit 値の形の確認

**説明**: workflow.yaml や spec_change の記録から読んだ commit 値（base_commit、completed_at_commit、recorded_at_commit）は、git に渡す前に形を確かめる。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| base_commit、completed_at_commit、recorded_at_commit | `^[0-9a-f]{40}$` か `^[0-9a-f]{64}$` に一致 | 一致しなければ SPEC 変更の再入ではないとして次の判定へ進む（それだけで ABORT にはしない） |

値は整形しない。

#### FR12: all_merged

**説明**: implement.status が in_progress で全タスクの status が merged なら route=all_merged。

**ビジネスルール**:
- 全タスクの journal の最後のイベントが merged なら skip_to_i3=true。
- 最後のイベントが無いか merged 以外のタスクがあれば skip_to_i3=false とし、reason にそのタスク ID をすべて書く。オーケストレーターはその場合、既存のゲート拒否の終端に進む。

#### FR13: mid_resume

**説明**: implement.status が in_progress で、reconciled state（queue_state_core.py による判定。queue-state.py と同じ）が in_flight（最後の journal イベントが launched）か unrecorded_merged のタスクがあれば、route=mid_resume、skip_to_i3=false。

#### FR14: infra_resume

**説明**: reconciled state が failed のタスクが少なくとも 1 つあれば、route=infra_resume、skip_to_i3=false。

#### FR15: rework

**説明**: status が pending のタスクが少なくとも 1 つあれば、route=rework、skip_to_i3=false。Step A.6 の failed からの復帰もここに当たる。

#### FR16: protocol_error（どれにも当たらない場合）

**説明**: FR8 から FR15 のどれにも当たらなければ、route=protocol_error、skip_to_i3=false とし、reason に問題の workflow.yaml の状態（implement の status と、タスクの status ごとの数）を書く。

#### FR17: 判定の順

**説明**: 判定はこの順で行い、最初に当たったものを返す。

**処理フロー**:
```mermaid
flowchart TD
    A[開始] --> B[FR3 feature 名の検証]
    B --> C[workflow.yaml の読み込みと FR4]
    C --> D[FR5 task id の検証]
    D --> E[FR6 git と flock の事前確認]
    E --> F[FR7 implement の status]
    F --> G[FR8 fresh]
    G --> H[FR9 spec_change]
    H --> I[FR12 all_merged]
    I --> J[FR13 mid_resume]
    J --> K[FR14 infra_resume]
    K --> L[FR15 rework]
    L --> M[FR16 protocol_error]
```

#### FR18: 実行時のエラー

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| 引数の誤り | 引数が欠けている、または不正 | 終了コード 2 |
| 読み取りの失敗 | workflow.yaml や journal を読めない、または共通モジュールを読み込めない | 終了コード 1 |

どちらも stdout には何も出さず、stderr に固定の文と問題のパスだけを書く。

#### FR19: Step I.0 の書き換え

**説明**: Step I.0 の項目 1・2・3・5 を、スクリプトの呼び出しと結果ごとの扱いに置き換える。

**ビジネスルール**:
- 見出し「## Step I.0: Preconditions」、項目の番号 1-5、項目 4 は残す。
- 散文として残すものは次のとおり。
    - 項目 2 の「identifier validation gate / identifier gate」という呼び名と「検証した値だけを Step I.1/I.2 のシェルコマンドに埋め込む」規則。
    - protocol_error と 0 以外の終了コードのときは reason を添えて ABORT すること。
    - skip_to_i3=true のときは Step I.1 を実行し、Step I.2 を飛ばして、同じターンで Step I.3 に進むこと。
    - all_merged で skip_to_i3=false のときは既存のゲート拒否の終端に進み、タスクを名指しすること。
    - mid_resume のときは Step I.1 → Step I.2.a の Resume reconcile に渡すこと。
    - Step A.6 からの復帰が rework の route として扱われること。

#### FR20: 既存の doc-contract テストの書き換え

**説明**: 削る散文を固定している既存テストは、新しい散文（呼び出しと結果の扱い）を確かめる形に書き換える。

**ビジネスルール**:
- test-docs の記録が参照しているクラス名とメソッド名は残す。
- 分岐の中身は新しいテスト `tests/test_implement_entry.py` に移す。

## 5. 非機能要件

### 5.1 パフォーマンス要件
- 定めない。

### 5.2 セキュリティ要件
- 認証: 該当なし
- 認可: 該当なし
- データ保護: 書き換えた文書とテストに、Notion の URL とホームディレクトリ配下の絶対パスを入れない（NFR7）。
- 入力検証: feature 名（FR3）、task id（FR5）、commit 値（FR11）を検証してから使う。git はシェルを介さず引数リストで呼ぶ（NFR2）。

### 5.3 可用性要件
- 定めない。

### 5.4 保守性要件
- NFR1: 判定の結果（受け入れるか ABORT するか、Step I.2 を飛ばすか、ゲート拒否で終わるか）は、今の散文と変えない。
- NFR2: 読み取りだけにする。ファイルの作成・変更・削除と commit はしない。git はシェルを介さず引数リストで呼ぶ。
- NFR3: 判定に使うのは、commit 済みの事実（workflow.yaml、rework.yaml、journal、git の履歴）と環境の確認結果だけにする。セッションの記憶やワーカーの自然言語の出力は使わない。
- NFR4: reconciled state と journal の読み取りは queue_state_core.py を queue-state.py と同じやり方で読み込んで使い、作り直さない。YAML は PyYAML の safe_load で読む。
- NFR5: テストは標準ライブラリの unittest だけで書く。git が要るケースは一時ディレクトリの使い捨てリポジトリで作り、本物の `~/.claude` には触らない。
- NFR6: Step I.0 の新しい呼び出しは destructive-guard と interpreter-mismatch-guard に止められない形にする。
- NFR7: 書き換えた文書とテストに、Notion の URL とホームディレクトリ配下の絶対パスを入れない。
- NFR8: version の minor / major は上げない（patch は Actions が上げる）。

### 5.5 互換性要件
- git ≥ 2.40 と flock を前提とし、無ければ protocol_error を返す（FR6）。

## 6. UI/UX要件

### 6.1 画面設計要件
画面・UI は無い。

### 6.2 画面遷移
該当なし。

### 6.3 レスポンシブ対応
該当なし。

## 7. データ要件

### 7.1 データモデル概要
新しいデータは作らない。読み取るデータは FR2 のとおり。

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| 出力 | route | 文字列 | ○ | fresh / rework / infra_resume / spec_change / mid_resume / all_merged / protocol_error |
| 出力 | skip_to_i3 | 真偽値 | ○ | Step I.2 を飛ばして Step I.3 に進むか |
| 出力 | reason | 文字列 | ○ | 空でない |

### 7.3 データ保持期間
| データ種別 | 保持期間 |
|------------|----------|
| 該当なし | - |

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| git | 引数リストでのコマンド実行（integration worktree の中） | HEAD、祖先関係、first-parent の履歴、各 commit の workflow.yaml |
| flock | PATH 上で実行できるかの確認 | なし |

### 8.2 API仕様要件
CLI の形は FR1 と FR18 のとおり。

## 9. 制約条件

### 9.1 技術的制約
- 読み取りだけにする（NFR2）。
- reconciled state は queue_state_core.py を使って求める（NFR4）。
- YAML は PyYAML の safe_load で読む（NFR4）。
- テストは標準ライブラリの unittest だけで書く（NFR5）。

### 9.2 ビジネス上の制約
- 判定の結果は今の散文と変えない（NFR1）。
- version の minor / major は上げない（NFR8）。

### 9.3 スケジュール制約
- 定めない。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/implement-entry-script/**`
- `test-docs/implement-entry-script/**`

`feature-docs/implement-entry-script/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/implement-entry-script/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/implement-entry-script/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/implement-entry-script/` ディレクトリを生成しないが、宣言された `test-docs/implement-entry-script/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| SPEC 変更の遷移が、implement を pending にする commit より前に、workflow.yaml の他の変更を別の commit に分けて書く | 中 | 前提 A15 として、そのような書き方をしない |

### 10.2 ビジネスリスク
| リスク | 発生確率 | 影響度 | 対応策 |
|--------|----------|--------|--------|
| なし | - | - | - |

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC1: `scripts/implement-entry.py --feature F --project-root P` が {route, skip_to_i3, reason} だけを持つ JSON を返し、route は 7 つの語彙のどれかである。（FR1、FR2）
- [ ] AC2: 識別子の検証（feature と task id）、項目 1 の前提、git と flock の事前確認が同じスクリプトに入っていて、失敗すると protocol_error を返し、reason に問題の値をエスケープして入れる。（FR3、FR4、FR5、FR6）
- [ ] AC3: fresh、spec_change、all_merged（skip_to_i3 が true と false の両方）、mid_resume、infra_resume、rework、protocol_error を、FR17 の順で判定する。（FR7〜FR17）
- [ ] AC4: Step I.0 の項目 1・2・3・5 がスクリプトの呼び出しと結果ごとの扱いに置き換わっていて、見出し、項目の番号、項目 4、項目 2 の埋め込みの規則、Step A.6 の段落が残っている。（FR19）
- [ ] AC5: 今の散文の分岐ごとのテストケースを先に書き、失敗を確かめてから実装している。（FR3〜FR16）
- [ ] AC6: 既存の doc-contract テストが、test ID を変えずに新しい散文に合わせて書き換えられていて、`python3 -m unittest discover -s tests` が通る。（FR20、NFR5）
- [ ] AC7: スクリプトの実行の前後で、integration worktree のファイルと ref が変わっていない。（NFR2）

### 11.2 KPI
| 指標 | 目標値 | 測定方法 |
|------|--------|----------|
| 定めない | - | - |

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: fresh（TS-5）、spec_change（TS-6）、all_merged（TS-10）、mid_resume（TS-11）、infra_resume（TS-12）、rework（TS-13）
- [ ] 異常系: feature 名の不正（TS-1）、workflow.yaml の前提の不足（TS-2）、task id の不正（TS-3）、git と flock の不足（TS-4）、どれにも当たらない状態（TS-14）、想定外の implement.status（TS-15）、引数の誤りと読み取りの失敗（TS-16）
- [ ] 境界値: SPEC 変更の条件を 1 つずつ崩す（TS-7）、履歴の確認（TS-8）、commit 値の形（TS-9）
- [ ] セキュリティ: feature 名・task id・commit 値の検証（TS-1、TS-3、TS-9）、実行の前後で作業ツリーと ref が変わらない（TS-17）
- [ ] パフォーマンス: 該当なし
- [ ] 文書: Step I.0 の doc-contract（TS-18）

各シナリオの内容は SPEC.md の Test Scenarios に書く。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| F | `--feature` に渡す feature 名 |
| P | `--project-root` に渡すメインリポジトリのルート |
| route | スクリプトが返す入口の種類。fresh / rework / infra_resume / spec_change / mid_resume / all_merged / protocol_error |
| skip_to_i3 | true のとき、オーケストレーターは Step I.1 を実行し、Step I.2 を飛ばして同じターンで Step I.3 に進む |
| reconciled state | queue_state_core.py による各タスクの状態の判定（queue-state.py と同じ） |
| 現在の tip | integration worktree の HEAD |
| 真の祖先 | 祖先で、同じ commit ではないもの |

## 14. 確認事項

### 14.1 確認済み事項

- [x] route.precedence（route の優先順）: FR17 の順にする。
- [x] route.fresh-detection（fresh の判定）: 「pending で base_commit が無いか null」で判定する。
- [x] route.all-merged-journal-mismatch（全タスク merged で journal が食い違うとき）: route=all_merged、skip_to_i3=false、reason にタスク ID を入れ、オーケストレーターが既存のゲート拒否の終端に進む。route の語彙は増やさない。
- [x] route.spec-change-history-check（SPEC 変更の履歴の確認）: FR10 のとおり、recorded_at_commit の後で workflow.yaml を変えた最初の commit で判定する。
- [x] scope.item1（項目 1 の扱い）: 項目 1 もスクリプトに入れる。
- [x] cli.arguments（引数）: `--feature F --project-root P` にする。
- [x] output.offending-value（問題の値の出し方）: 識別子の検証に失敗したときは、reason にフィールド名と JSON でエスケープした値を入れる。commit 値の形が不正なときは SPEC 変更の再入でないと判定するだけで、ABORT にはしない。
- [x] route.other-implement-status（implement の status が他の値のとき）: failed の入口は fresh でない入口と同じ条件で判定する。pending、in_progress、failed 以外は protocol_error にする。
- [x] tests.existing-doc-contracts（既存の doc-contract テスト）: test ID（クラス名とメソッド名）を変えずに書き換え、分岐の中身はスクリプトのテストに移す。

### 14.2 未確認・保留事項
- なし

### 14.3 前提
- A1: 見出し「## Step I.0: Preconditions」と項目の番号 1-5 は残す（'Step I.0 step 2' と 'Step I.0 step 4' が implement-phase.md、phase-state.md、テストから参照されているため）。
- A2: 項目 4（MERGE_SCRIPT の解決と、信頼できる場所への fallback）は対象外で、散文のまま残す。
- A3: スクリプトは読み取りだけで、git は確認用のコマンドだけを使う。
- A4: reconciled state は queue_state_core.py を使って求める。
- A5: YAML は PyYAML の safe_load で読む（PyYAML は実行時依存として認められている）。
- A6: version の minor / major は上げない。
- A7: route の優先順は order_a（FR17）。
- A8: fresh は「pending で base_commit が無いか null」で判定する。
- A9: 全タスク merged で journal が食い違うときは、route=all_merged、skip_to_i3=false、reason にタスク ID を入れ、オーケストレーターが既存のゲート拒否の終端に進む。route の語彙は増やさない。
- A10: SPEC 変更の履歴の確認は first_status_commit で行う（FR10）。
- A11: 項目 1 もスクリプトに入れる。
- A12: 引数は `--feature F --project-root P` にする。受け入れ条件の `--feature F` に `--project-root` を足した形になる。
- A13: 識別子の検証に失敗したときは、reason にフィールド名と JSON でエスケープした値を入れる。commit 値の形が不正なときは SPEC 変更の再入でないと判定するだけで、ABORT にはしない。
- A14: implement が failed の入口は、fresh でない入口と同じ条件で判定する。pending、in_progress、failed 以外は protocol_error にする。
- A15: SPEC 変更の遷移は、implement を pending にする commit より前に、workflow.yaml の他の変更を別の commit に分けて書かない。
- A16: 既存の doc-contract テストは test ID（クラス名とメソッド名）を変えずに書き換え、分岐の中身はスクリプトのテストに移す。
- A17: 引数の誤りは終了コード 2、読み取りや読み込みの失敗は終了コード 1 で stdout は空。Step I.0 は 0 以外の終了コードも ABORT として扱う。

## 15. 参考資料

- `implement-phase.md` の Step I.0
- queue-state.py、queue_state_core.py
