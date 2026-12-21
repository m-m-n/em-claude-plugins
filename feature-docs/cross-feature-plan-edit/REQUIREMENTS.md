---
title: "cross-feature-plan-edit"
created_date: 2026-12-20
status: draft
---

# cross-feature-plan-edit - 要件定義書

## 1. 概要

### 1.1 背景
他フィーチャーのタスク計画（`feature-docs/{x}/tasks/taskNNNN.md`）を変更する作業は、em-workflow に正規の経路が無く、オーケストレーターの手編集に頼っている。

### 1.2 目的
- 他フィーチャーのタスク計画を変更する正規の経路を、対象パスごとに宣言する形で em-workflow に用意し、オーケストレーターの手編集に頼らないようにする。
- この経路で行った変更を、スコープ検証・レビュー・検証の対象にする。
- 他フィーチャーのタスク計画の修正だけを変更とするフィーチャーを、手編集なしで最後まで走らせる。

### 1.3 スコープ
- 対象:
    - `references/contracts/planner-contract.md` の `## Other-feature documents` のスコープ規則
    - `em-workflow/scripts/validate-worker-output.py` の `other_feature_doc_in_scope` と、他フィーチャーのタスク計画の Files パス集合の検査、タスク 0 件の計画結果の検査
    - `agents/implementation-planner.md` の Other-feature documents の stage 2
    - `create-plan-phase.md` section 2a のタスク 0 件の例外
    - `em-workflow/scripts/implement-entry.py` と `references/implement-phase.md` Step I.0 のタスク 0 件の経路
    - 上記を確かめるテスト（end-to-end テストを含む）
- 対象外:
    - 他フィーチャーの `workflow.yaml`（`tasks.*.files` を含む）
    - 他フィーチャーの `phase-state/` と `design/mockups/`、`feature-docs/LESSONS.md`、自フィーチャーのディレクトリ
    - 他フィーチャーの test-docs の記録やコード（変更が要る場合は、このフィーチャーの通常の実装タスクで扱う）
    - rework の経路
    - プラグインの version の手動変更

## 2. ビジネス要件

### 2.1 ビジネス目標
- 他フィーチャーのタスク計画（`feature-docs/{x}/tasks/taskNNNN.md`）を変更する正規の経路を、対象パスごとに宣言する形で用意し、オーケストレーターの手編集に頼らないようにする。
- この経路で行った変更を、スコープ検証・レビュー・検証の対象にする。
- 他フィーチャーのタスク計画の修正だけを変更とするフィーチャーを、手編集なしで完了させる。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow の利用者 | 他フィーチャーのタスク計画を修正するフィーチャーを em-workflow で走らせる |

### 2.3 期待される効果
- 他フィーチャーのタスク計画の修正が、オーケストレーターの手編集なしで行われる。
- 修正した文書が、スコープ検証・宣言された変更集合・レビュー対象に含まれる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | 他フィーチャーのタスク計画を修正するだけのフィーチャーを完了させる | em-workflow（オーケストレーター、implementation-planner） | 高 |

### 3.2 ユースケース詳細

#### UC01: 他フィーチャーのタスク計画を修正するだけのフィーチャーを完了させる

**アクター**: em-workflow（オーケストレーター、implementation-planner）

**事前条件**:
- 修正対象は他フィーチャーの `tasks/` 直下の Markdown ファイルである。

**基本フロー**:
1. implementation-planner が stage 1 の依頼結果を返す。
2. オーケストレーターが対象パスに `expect_digest` 付きの `amend_other_feature` ターゲットを付与して stage 2 を dispatch する。
3. implementation-planner が対象を修正し、`payload.other_feature_doc_fixes` で宣言する。タスクは 0 件。
4. validator が stage 2 の結果を検証し、`workflow.yaml` に空の `tasks` が記録され、create-plan が完了する。
5. implement は implementer を起動せずに完了する。
6. review が修正した文書をレビュー対象として扱い、verify が完了する。

**代替フロー**:
- 修正で Files パス集合の変更が必要な場合、planner は対象に何も書かず `status: blocked` を返す。
- `other_feature_doc_fixes` の宣言が無いタスク 0 件の計画結果は却下される。

**事後条件**:
- 他フィーチャーのタスク計画が修正され、手編集なしで create-plan・implement・review・verify を通過している。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 他フィーチャーの tasks/*.md を Other-feature documents の経路に入れる | 他フィーチャーの `tasks/` 直下の Markdown ファイルをスコープ内にする | 高 |
| FR2 | 既存の経路の仕組みをそのまま使う | 2 段階の経路と既存の記録・検証・レビュー対象化をそのまま適用する | 高 |
| FR3 | 修正する他フィーチャーのタスク計画の Files セクションを変えない | Files パス集合の変更を禁止し、validator が却下する | 高 |
| FR4 | planner 向け文書に tasks/ の場合を書く | implementation-planner.md の stage 2 に tasks/ の場合と FR3 の不変条件を書く | 高 |
| FR5 | create-plan でのタスク 0 件の計画 | 他フィーチャー修正の宣言があるときだけタスク 0 件を認める | 高 |
| FR6 | タスク 0 件での implement の開始 | implement-entry.py が `protocol_error` 以外の経路を返す | 高 |
| FR7 | 文書だけのフィーチャーが手編集なしで最後まで完了する | create-plan から verify までを手編集なしで通過し、end-to-end テストで確かめる | 高 |

### 4.2 機能詳細

#### FR1: 他フィーチャーの tasks/*.md を Other-feature documents の経路に入れる

**説明**: `references/contracts/planner-contract.md` の `## Other-feature documents` のスコープ規則を変更し、他フィーチャーの `tasks/` ディレクトリ直下の Markdown ファイルをスコープ内にする。`em-workflow/scripts/validate-worker-output.py` の `other_feature_doc_in_scope` にも同じ変更を入れる。

**ビジネスルール**:
- スコープ内: `feature-docs/{x}/tasks/{name}.md`。x は計画中のフィーチャーではない。正規化後のセグメント数がちょうど 4 で、最後のセグメントが `.md` で終わる。
- `tasks/` 配下のより深いパスはスコープ外のまま。
- `phase-state/` と `design/mockups/` の中のパスはスコープ外のまま。
- planner-contract.md の condition 4 と、スコープ外を述べる文をこれに合わせて更新する。
- `other_feature_doc_in_scope` の `("phase-state", "tasks")` のタプルによる検査は削除せず、別々の検査に分け、`phase-state/` の除外を残す。

**バリデーション**:
| 項目 | ルール | エラーメッセージ |
|------|--------|------------------|
| `feature-docs/other/tasks/task0001.md`（`./`、バックスラッシュ、`//` を含む正規化前の表記を含む） | スコープ内 | - |
| `feature-docs/self/tasks/task0001.md`（自フィーチャー） | スコープ外 | - |
| `feature-docs/other/tasks/sub/a.md` | スコープ外 | - |
| `feature-docs/other/tasks/task0001.txt` | スコープ外 | - |
| `feature-docs/other/phase-state/x.md` | スコープ外 | - |
| `feature-docs/other/design/mockups/a.md` | スコープ外 | - |

#### FR2: 既存の経路の仕組みをそのまま使う

**説明**: 他フィーチャーのタスク計画は、既存の 2 段階の経路だけで修正する。

**処理フロー**:
```mermaid
flowchart TD
    A[stage 1: 依頼結果] --> B[オーケストレーターが expect_digest 付きの amend_other_feature ターゲットを付与]
    B --> C[stage 2: payload.other_feature_doc_fixes で修正を宣言]
    C --> D[layer 4 のスコープ検証]
    D --> E[phase-state/create-plan.yaml に other_feature_doc_fixes を記録]
    E --> F[宣言された変更集合に含める]
    F --> G[review の changed_files に含める]
```

**ビジネスルール**:
- 次をそのまま適用する。
    - 修正したパスの layer 4 のスコープ検証
    - `phase-state/create-plan.yaml` への `other_feature_doc_fixes` の記録
    - 宣言された変更集合への算入（create-plan-phase.md section 12）
    - review の `changed_files` への算入（除外されるのは自フィーチャーの feature-docs だけ）
- 新しい write_policy の action、worker、validator のエラーコード、ゲート、質問は追加しない。

#### FR3: 修正する他フィーチャーのタスク計画の Files セクションを変えない

**説明**: 他フィーチャーの `workflow.yaml` の `tasks.*.files` はこの経路のスコープ外で、そのフィーチャーの files の正本であり続ける。これとのずれを防ぐため、他フィーチャーのタスク計画の修正では `### Files to Create` と `### Files to Modify` に並ぶパスの集合（`extract_task_plan_files` が返す集合）を変えない。

**ビジネスルール**:
- その集合の変更が必要な場合、planner は対象パスに何も書かず、そのパスを示して `status: blocked` を返す。
- validator が dispatch 時の内容を得る方法は create-plan フェーズで決める。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `other-feature-doc-fix` | stage 2 の結果で修正した他フィーチャーのタスク計画の Files パス集合が、dispatch 時の内容と異なる | validator が却下する |

#### FR4: planner 向け文書に tasks/ の場合を書く

**説明**: `agents/implementation-planner.md` の Other-feature documents の stage 2 に、他フィーチャーのタスク計画も付与・修正の対象になることを書き、FR3 の Files の不変条件を引用する。

**ビジネスルール**:
- implementation-planner.md ではスコープ規則を再掲しない。
- `skills/plan-writing/SKILL.md` の `## Feature-docs Files` の規則は変えない。どのタスクの `files` も feature-docs のパスを持たず、他フィーチャーの文書はタスクではなく planner が変更する。

#### FR5: create-plan でのタスク 0 件の計画

**説明**: planner の `replace_planning` の結果で、`tasks_patch.entries` が空で引き継ぐタスクも無いものは、同じ stage 2 の結果が `other_feature_doc_fixes` を 1 件以上宣言するときだけ認める。

**ビジネスルール**:
- 宣言が無ければ却下する。
- 認めた場合、`workflow.yaml` に空の `tasks` マッピングを記録し、create-plan は通常どおり完了する。
- この例外はすべての tier に適用する。minimal tier では、タスクのエントリをちょうど 1 件登録するという create-plan-phase.md section 2a の規則より優先する。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| タスク 0 件の計画結果の却下 | `tasks_patch.entries` が空で、`other_feature_doc_fixes` の宣言が無い | 却下する |

#### FR6: タスク 0 件での implement の開始

**説明**: create-plan が完了し、`tasks` が空のマッピングで、implement の状態が pending の `workflow.yaml` に対し、`em-workflow/scripts/implement-entry.py` は `protocol_error` 以外の経路を `skip_to_i3` true で返す。

**ビジネスルール**:
- Step I.1 は実行する。Step I.2 は飛ばし、implementer を起動しない。Step I.3 で `completed_at_commit` を設定する。
- `references/implement-phase.md` Step I.0 にこの経路を書く。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| `protocol_error` | `tasks` が無い、またはマッピングでない | 従来どおり `protocol_error` を返す |

#### FR7: 文書だけのフィーチャーが手編集なしで最後まで完了する

**説明**: 他フィーチャーの `tasks/taskNNNN.md` の修正だけを変更とするフィーチャーが、実装タスク 0 件で、オーケストレーターの手編集なしに create-plan・implement・review・verify を通過する。

**ビジネスルール**:
- review は修正した文書をレビュー対象として扱い、verify は完了する。
- end-to-end テストで次の流れを確かめる。stage 2 の結果の検証、空の tasks での `workflow.yaml` の更新、implement-entry の実行、implement の完了、`em-workflow/scripts/next-action.py` による review と verify への遷移。

## 5. 非機能要件

### 5.1 パフォーマンス要件
該当なし。

### 5.2 セキュリティ要件
- 入力検証: 他フィーチャーのタスク計画の内容は、worker-envelope.md の Untrusted-Input Handling に従う信頼できないデータとして扱う（NFR4）。
- データ保護: planner が書き込む内容は Doc Redaction に従う（NFR4）。

### 5.3 可用性要件
- 無人実行: この経路はゲートも質問も追加しないため、`--batch` の実行はこの経路で止まらない（NFR3）。

### 5.4 保守性要件
- 既存の除外を残す（NFR1）: フィーチャーディレクトリの `phase-state/` と `design/mockups/`、`workflow.yaml`、`feature-docs/LESSONS.md`、自フィーチャーのディレクトリは、この経路のスコープ外のまま。これらの除外を固定する既存テストは残す。スコープ外からスコープ内に移すのは tasks/ の検査だけ。
- validator は例外を出さない（NFR2）: `validate-worker-output.py` で新設・変更する検査は、不正な入力をその検査自身のコードのエラーとして報告し、例外を出さない。
- テストの決まり（NFR5）: テストは標準ライブラリの unittest だけを使い、`tests/test_*.py` に置き、`python3 test/run-tests.py` で通る。

### 5.5 互換性要件
該当なし。

## 6. UI/UX要件

該当なし（ユーザーインターフェースを持たない）。

## 7. データ要件

### 7.1 データモデル概要
該当なし。

### 7.2 データ項目
| エンティティ | 項目名 | 型 | 必須 | 説明 |
|--------------|--------|-----|------|------|
| workflow.yaml | `tasks` | マッピング | ○ | タスク 0 件の計画では空のマッピングを記録する（FR5） |
| phase-state/create-plan.yaml | `other_feature_doc_fixes` | リスト | × | 他フィーチャーの文書の修正の記録（FR2） |

### 7.3 データ保持期間
該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- 新しい write_policy の action、worker、validator のエラーコード、ゲート、質問は追加しない（FR2）。
- テストは標準ライブラリの unittest だけを使う（NFR5）。

### 9.2 ビジネス上の制約
- プラグインの version は手で変えない（A7）。

### 9.3 スケジュール制約
該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。他フィーチャーの文書の修正（`other_feature_doc_fixes`）が宣言された変更集合に含まれる扱いは create-plan-phase.md section 12 に従う。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/cross-feature-plan-edit/**`
- `test-docs/cross-feature-plan-edit/**`

`feature-docs/cross-feature-plan-edit/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/cross-feature-plan-edit/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/cross-feature-plan-edit/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 修正したタスク計画の Files セクションと、そのフィーチャーの `workflow.yaml` の `tasks.*.files` がずれる | 高 | Files パス集合の変更を禁止し、validator が `other-feature-doc-fix` で却下する（FR3、A2） |
| verify フェーズのタスク 0 件の扱いは、関連ファイルが入力に無く確認していない | 中 | FR7 で必要な振る舞いを定め、必要な変更は planner が確かめる（A4） |

### 10.2 ビジネスリスク
該当なし。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1（FR1, NFR1）: `other_feature_doc_in_scope` は `feature-docs/other/tasks/task0001.md` とその正規化前の表記（`./`、バックスラッシュ、`//`）に true を返す。`feature-docs/self/tasks/task0001.md`（自フィーチャー）、`feature-docs/other/tasks/sub/a.md`、`feature-docs/other/tasks/task0001.txt`、`feature-docs/other/phase-state/x.md`、`feature-docs/other/design/mockups/a.md` には false を返す。
- [ ] AC-2（FR1, FR4）: planner-contract.md のスコープの condition 4 とスコープ外を述べる文に、他フィーチャーの tasks/ 直下の Markdown ファイルを認めること、`phase-state/` と `design/mockups/` は除外のままであることが書かれている。implementation-planner.md の stage 2 が tasks/ の場合を扱い、FR3 の不変条件を引用している。文書テストがこの文言を固定する。
- [ ] AC-3（FR2）: `feature-docs/other/tasks/task0001.md` について、stage 1 の依頼結果が検証を通る。`expect_digest` 付きの `amend_other_feature` ターゲットを持つ stage 2 の dispatch が検証を通る。stage 2 の修正の宣言が検証を通り、phase-state.py で `other_feature_doc_fix` として記録される。scope-verify が付与したパスの `modified` の変更を受け入れる。
- [ ] AC-4（FR3）: 修正した他フィーチャーのタスク計画で `### Files to Create` / `### Files to Modify` のパス集合を変えた stage 2 の結果は `other-feature-doc-fix` で却下される。受け入れ条件など他のセクションだけを変えた結果は受け入れられる。
- [ ] AC-5（FR5）: `tasks_patch.entries` が空の `replace_planning` の結果は、`other_feature_doc_fixes` を 1 件以上宣言すれば受け入れられ、宣言が無ければ却下される。create-plan-phase.md section 2a にタスク 0 件の例外が書かれている。
- [ ] AC-6（FR6）: implement-entry.py は、create-plan 完了・`tasks: {}`・implement pending のとき、`protocol_error` 以外の経路を `skip_to_i3` true で出力する。`tasks` が無い、またはマッピングでないときは `protocol_error` を出力する。implement-phase.md Step I.0 にこの経路と扱いが書かれている。
- [ ] AC-7（FR7, FR2）: end-to-end テストが、他のフィクスチャフィーチャーの tasks/task0001.md の修正だけを変更とするフィクスチャフィーチャーを動かす。stage 2 の検証から `workflow.yaml` の更新、implement-entry、implement の完了、next-action による review と verify への遷移までが、手編集なしで進む。修正したパスが宣言された変更集合と review の changed_files に含まれる。
- [ ] AC-8（NFR1, NFR2, NFR5）: tasks/ がスコープ外であることを確かめていた既存テストを新しい規則に合わせて更新する。`phase-state/` と `design/mockups/` の除外の検査は残る。`python3 test/run-tests.py` が通る。

### 11.2 KPI
該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: TS-1 スコープ判定は他フィーチャーの tasks/*.md だけを受け入れる。AC-1 の表どおりの結果になる。
- [ ] 正常系: TS-2 契約と planner の文言。planner-contract のスコープ規則と implementation-planner の stage 2 の文言が新しいスコープに合い、`test_other_feature_docs_planner_contract` の matcher が合わせて更新されている。
- [ ] 正常系: TS-3 tasks/ のパスについての依頼・付与・修正・記録。validator が各段階を受け入れ、phase-state.py が修正を追記し、scope-verify が変更を受け入れる。
- [ ] 異常系: TS-4 Files セクションの変更の却下。Files パス集合を変えると `other-feature-doc-fix` になり、受け入れ条件だけの変更は通る。
- [ ] 境界値: TS-5 エントリ 0 件の計画結果。修正の宣言が 1 件以上あれば受け入れ、無ければ却下する。
- [ ] 境界値: TS-6 空の tasks での implement-entry。`protocol_error` 以外の経路を `skip_to_i3` true で返す。tasks が無い、またはマッピングでなければ `protocol_error` になる。
- [ ] 正常系: TS-7 文書だけのフィーチャーの end-to-end。手編集なしで流れが完了し、修正したパスが変更集合とレビュー対象に含まれる。
- [ ] 回帰: TS-8 全テスト。`python3 test/run-tests.py` が通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 他フィーチャーのタスク計画 | 計画中のフィーチャー以外のフィーチャーの `feature-docs/{x}/tasks/taskNNNN.md` |
| Other-feature documents の経路 | planner-contract.md の `## Other-feature documents` が定める、stage 1 の依頼・`amend_other_feature` の付与・stage 2 の修正の宣言からなる 2 段階の経路 |
| Files パス集合 | タスク計画の `### Files to Create` と `### Files to Modify` に並ぶパスの集合（`extract_task_plan_files` が返す集合） |
| タスク 0 件の計画 | `tasks_patch.entries` が空で、引き継ぐタスクも無い `replace_planning` の結果 |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 対象とする他フィーチャーの文書の範囲: `tasks/*.md`（`tasks/` 直下の Markdown ファイル）

### 14.2 未確認・保留事項
requirements-analyst が置いた前提（いずれも変更可能）。

- [ ] A1: 認めるのは他フィーチャーの tasks/ 直下の Markdown ファイルだけで、回答「tasks/*.md」に合わせている。tasks/ 配下のより深いパスはスコープ外のまま。
- [ ] A2: 修正した計画の Files セクションとそのフィーチャーの `workflow.yaml` の `tasks.*.files` のずれは、Files パス集合の変更を禁止して扱う（FR3）。他フィーチャーの `workflow.yaml` はこの経路では変更しない。発端となった事例で変えたのは受け入れ条件だけである。
- [ ] A3: タスク 0 件の計画は、他フィーチャーの修正の宣言が 1 件以上あるときだけ、すべての tier で認める。
- [ ] A4: verify フェーズのタスク 0 件の扱いは、そのファイルが入力に無かったため確認していない。必要な振る舞いは FR7 が定め、必要な変更は planner が確かめる。
- [ ] A5: 修正した受け入れ条件に合わせて他フィーチャーの test-docs の記録やコードの変更が要る場合、それらは feature-docs の外にあるため、このフィーチャーの通常の実装タスクで扱う。この経路では変更しない。
- [ ] A6: rework の経路は変えない。rework が合成するタスクは引き続き feature-docs のパスを持たず、`amend_other_feature` は引き続き implementation-planner の create-plan の dispatch でだけ有効である。
- [ ] A7: プラグインの version は手で変えない。patch の更新はリポジトリの Actions のワークフローに任せる。

## 15. 参考資料

- `references/contracts/planner-contract.md`: `## Other-feature documents`
- `references/contracts/worker-envelope.md`: Untrusted-Input Handling、Doc Redaction
- `references/phases/create-plan-phase.md`: section 2a、section 12
- `references/implement-phase.md`: Step I.0
- `skills/plan-writing/SKILL.md`: `## Feature-docs Files`
