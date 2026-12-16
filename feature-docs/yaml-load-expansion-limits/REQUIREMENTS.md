---
title: "yaml-load-expansion-limits"
created_date: 2026-12-16
status: draft
---

# yaml-load-expansion-limits - 要件定義書

## 1. 概要

### 1.1 背景
feature-docs 配下の YAML（tier.yaml / workflow.yaml / reviews/roundN.yaml）は、tier.py / collect-retrospect.py / verify-record.py が読み込む。

### 1.2 目的
- feature-docs 配下の YAML（tier.yaml / workflow.yaml / reviews/roundN.yaml）を書き換えられる者が、tier.py / collect-retrospect.py / verify-record.py にメモリや CPU を使い切らせることができないようにする
- 読み込み経路の上限（入力バイト数・深さ・展開後のノード数）とマージキーの扱いを 3 スクリプトで揃え、保存側と読み込み側の上限を一致させる

### 1.3 スコープ
- 対象は feature-docs の YAML を読む 3 スクリプト（tier.py / collect-retrospect.py / verify-record.py）の経路だけ（FR1 に挙げる経路）。
- tier.py の `_load_rules`（プラグイン自身のルール表）、decision JSON の読み込み、next-action.py は変えない。

## 2. ビジネス要件

### 2.1 ビジネス目標
- feature-docs 配下の YAML を書き換えられる者が、3 スクリプトにメモリや CPU を使い切らせることができないようにする
- 読み込み経路の上限とマージキーの扱いを 3 スクリプトで揃え、保存側と読み込み側の上限を一致させる

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow 利用者 | tier.py / collect-retrospect.py / verify-record.py を実行する |

### 2.3 期待される効果
- 敵対的な YAML を読んでも、各スクリプトが時間上限とメモリ上限の中で既存の失敗コードを返す
- 3 スクリプトに同じ入力を流すと、受け付けるか拒否するかが一致する

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | feature-docs の YAML を読み込む | em-workflow のスクリプト（tier.py / collect-retrospect.py / verify-record.py） | 高 |
| UC02 | 記録を保存する | tier.py record / verify-record.py | 高 |

### 3.2 ユースケース詳細

#### UC01: feature-docs の YAML を読み込む

**アクター**: tier.py / collect-retrospect.py / verify-record.py

**事前条件**:
- 読み込む YAML が feature-docs 配下にある

**基本フロー**:
1. 共通読み込み処理で、入力を上限 + 1 バイトまで読む
2. composition 中に深さ・ノード数・再帰する別名・マージキーを検査する
3. 検査を通った文書だけを Python オブジェクトに構築する

**代替フロー**:
- 上限違反・再帰する別名・マージキーを検出したら、その経路の既存の読み込み失敗コードで失敗する。何も書かない

**事後条件**:
- 上限内の正当な文書は、これまでどおり受け付けられる

#### UC02: 記録を保存する

**アクター**: tier.py record / verify-record.py

**事前条件**:
- 書こうとする記録（編集後のテキスト）がある

**基本フロー**:
1. 書こうとするテキストを、読み込み時と同じ上限で検査する
2. 検査を通ったら書く

**代替フロー**:
- tier.py record は decision-invalid、verify-record.py は edit-failed で失敗し、何も書かない

**事後条件**:
- tier.py record で書かれた記録は、後で record を実行したとき record-invalid にならず、そのまま返る

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | 共通の読み込み処理 | 対象の全読み込み経路が 1 つの共通読み込み処理を通る | 高 |
| FR2 | 入力バイト数の上限 | パース前に読むバイト数を 8 MiB までに制限する | 高 |
| FR3 | 深さの上限 | コンテナの入れ子を 64 段までにする | 高 |
| FR4 | 展開後ノード数の上限（待機中を含む） | ノードを 100,000 までにする | 高 |
| FR5 | 再帰する別名の拒否 | 自分自身を経路上に含むコンテナを拒否する | 高 |
| FR6 | マージキーの拒否 | マージキーを construction 前に拒否する | 高 |
| FR7 | 構築前検査 | FR2〜FR6 の検査を Python オブジェクト構築前に node グラフ上で行う | 高 |
| FR8 | 既存の失敗面を保つ | 各経路の既存の読み込み失敗コードで報告する | 高 |
| FR9 | tier.py record の保存前検査 | 書く前に再開時の読み込みと同じ上限を満たすか確かめる | 高 |
| FR10 | verify-record の保存前検査 | 編集後のテキストを書き込み前に共通読み込み処理で読み戻す | 高 |
| FR11 | upgrade と upgrade-complete の一致 | 同じ workflow.yaml を同じように受け付けるか拒否する | 高 |
| FR12 | verify-record の比較時間 | 比較（same）が上限内のノード数に比例する時間で終わる | 高 |
| FR13 | スクリプト固有の上限は残す | 既存のスクリプト固有の上限を共通の上限に加えて適用する | 高 |

### 4.2 機能詳細

#### FR1: 共通の読み込み処理

**説明**: feature-docs 配下の YAML を読む次の全経路は、1 つの共通読み込み処理を通る。上限値とマージキーの扱いは 1 か所で定義する。

- tier.py record（既存の phase-state/tier.yaml）
- tier.py upgrade（`--workflow`）
- tier.py upgrade-complete（workflow.yaml）
- collect-retrospect.py（workflow.yaml / reviews/roundN.yaml / phase-state/tier.yaml）
- verify-record.py（`--workflow` の読み込み。更新と `--cap-status` の両方。書き込み前の再読み込みも含む）

#### FR2: 入力バイト数の上限

**説明**: パース前に読むバイト数を 8 MiB（8,388,608 バイト）までに制限する。読み込み自体も上限 + 1 バイトで打ち切る。

**バリデーション**:
| 項目 | ルール | エラー |
|------|--------|--------|
| 入力バイト数 | 8,388,608 バイトちょうどは受け付け、1 バイトでも超えたら読み込み失敗 | 各経路の既存の読み込み失敗コード（FR8） |

#### FR3: 深さの上限

**説明**: コンテナの入れ子は 64 段までとする。ルートのコンテナが 1 段目で、入れ子 1 つごとに 1 段増える。composition 中にこの上限を確かめ、RecursionError に頼らない。

**バリデーション**:
| 項目 | ルール | エラー |
|------|--------|--------|
| 深さ | 64 段は受け付け、65 段は読み込み失敗 | 各経路の既存の読み込み失敗コード（FR8） |

#### FR4: 展開後ノード数の上限（待機中を含む）

**説明**: ノード（マッピング・シーケンス・スカラー。マッピングのキーも含む）は 100,000 までとする。

**ビジネスルール**:
- 別名は出現ごとに 1 ノードと数える。
- 走査ではノードを待機リストに積んだ時点で数えるので、待機中の子も数に入る。
- 上限を超えた時点で、それ以上積まずに失敗する。
- composition 中に作るノードにも同じ上限をかけ、construction の前に打ち切る。

**バリデーション**:
| 項目 | ルール | エラー |
|------|--------|--------|
| ノード数 | 100,000 は受け付け、100,001 は読み込み失敗 | 各経路の既存の読み込み失敗コード（FR8） |

#### FR5: 再帰する別名の拒否

**説明**: 自分自身を現在の経路上に含むコンテナ（例: `&a [*a]`、`&a {k: *a}`、`&a [&b [*a]]`）は読み込み失敗にする。

#### FR6: マージキーの拒否

**説明**: マージキー（平文の `<<` キー、または `!!merge` タグ。つまりノードのタグが `tag:yaml.org,2002:merge`）は、construction で展開される前に、どの経路でも拒否する。引用符付きの `'<<'` は通常の文字列キーとして扱う。

#### FR7: 構築前検査

**説明**: FR2〜FR6 の検査はすべて、Python オブジェクトを構築する前に node グラフ上で行う。上限を超えた文書からはオブジェクトを構築しない。

#### FR8: 既存の失敗面を保つ

**説明**: 上限違反とマージキーは、各経路の既存の読み込み失敗コードで報告する。stdout には何も出さない。stderr は固定コードの 1 行だけで、入力値・パス・ファイル本文は出さない。何も書かない。

**エラーケース**:
| 経路 | 失敗コード |
|------|------------|
| tier.py record | record-invalid |
| tier.py upgrade / upgrade-complete | workflow-unreadable |
| collect-retrospect.py | invalid-workflow / invalid-review-round / invalid-tier-record（ファイルごと） |
| verify-record.py（読み込み時） | `workflow-invalid: --workflow` |
| verify-record.py（書き込み前の再読み込み時） | edit-failed |

#### FR9: tier.py record の保存前検査

**説明**: tier.py record は、書こうとする記録のテキストが、再開時の読み込みと同じ上限（FR2〜FR6 と RECORD_MAX_NODES / RECORD_MAX_CHARACTERS / RECORD_MAX_DEPTH）を満たすことを、書く前に確かめる。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| decision-invalid | 書こうとする記録が上限を満たさない | 失敗し、何も書かない |

**ビジネスルール**:
- この検査を通って書かれた記録は、後で record を実行したとき record-invalid にならず、そのまま返る。

#### FR10: verify-record の保存前検査

**説明**: verify-record.py は、編集後のテキストを書き込み前に共通読み込み処理で読み戻す（`check_edited_text`）。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| edit-failed | 編集後のテキストが上限外、またはマージキーを含む | 失敗し、何も書かない |

#### FR11: upgrade と upgrade-complete の一致

**説明**: upgrade と upgrade-complete は、同じ workflow.yaml を同じように受け付けるか拒否する。マージキーを含む workflow.yaml は、どちらでも workflow-unreadable になる。

#### FR12: verify-record の比較時間

**説明**: 共有された部分構造を含む文書でも、verify-record.py の比較（same）は FR4 の上限内のノード数に比例する時間で終わる。上限を超える文書は、比較より前に読み込みで拒否する。

#### FR13: スクリプト固有の上限は残す

**説明**: 既存のスクリプト固有の上限はそのまま残し、共通の上限に加えて適用する。

- tier.py: RECORD_MAX_NODES（10000）/ RECORD_MAX_CHARACTERS（1000000）/ RECORD_MAX_DEPTH（32）
- collect-retrospect.py: MAX_COPY_NODES / MAX_COPY_DEPTH / MAX_COPY_BYTES と `check_expanded_size`

## 5. 非機能要件

### 5.1 パフォーマンス要件
- NFR4: 敵対的な入力のテストは、子プロセスごとに時間上限とアドレス空間の上限（既存パターン: BOUNDED_SECONDS / BOUNDED_MEMORY、RLIMIT_AS）を付けて、1 プロセスで実行する。CPU 負荷をかけるための並列実行や負荷ツールは使わない。

### 5.2 セキュリティ要件
- 入力検証: FR2〜FR7 のとおり。
- データ保護: NFR3: 失敗時は何も書かない。出力にはパス・入力値・ファイル本文を出さない（各スクリプトの既存の失敗の約束）。

### 5.3 可用性要件
該当なし。

### 5.4 保守性要件
- NFR1: ランタイム依存は PyYAML と Python 標準ライブラリだけ。テストコードは標準ライブラリだけを import し、PyYAML は import しない。
- NFR2: スクリプトの実行で em-workflow/ 配下に `__pycache__` を作らない（既存の bytecode テストが固定している）。共通の読み込み処理を兄弟モジュールに置く場合は、doc-redaction-guard と同じく、ファイルパスから bytecode 書き込みを切って読み込む。

### 5.5 互換性要件
- NFR5: 上限内の正当な文書（上限以内に収まる共有の別名を含む）は、これまでどおり受け付ける。

## 6. UI/UX要件

該当なし。

## 7. データ要件

### 7.1 対象データ
| ファイル | 読む経路 |
|----------|----------|
| phase-state/tier.yaml | tier.py record、collect-retrospect.py |
| workflow.yaml | tier.py upgrade（`--workflow`）/ upgrade-complete、collect-retrospect.py、verify-record.py（`--workflow`） |
| reviews/roundN.yaml | collect-retrospect.py |

### 7.2 共通の上限値
| 項目 | 上限 |
|------|------|
| 入力バイト数 | 8,388,608 バイト（8 MiB） |
| 深さ | 64 段 |
| ノード数 | 100,000 |

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約
- ランタイム依存は PyYAML と Python 標準ライブラリだけ（NFR1）。
- em-workflow/ 配下に `__pycache__` を作らない（NFR2）。

### 9.2 ビジネス上の制約
- プラグインの version は変えない（main への push 時に Actions が patch を上げる）。

### 9.3 スケジュール制約
該当なし。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/yaml-load-expansion-limits/**`
- `test-docs/yaml-load-expansion-limits/**`

`feature-docs/yaml-load-expansion-limits/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/yaml-load-expansion-limits/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/yaml-load-expansion-limits/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| tier.yaml の読み込み上限が 1 MiB から 8 MiB に上がる | 低 | 共通の上限値に今のコードにある最も緩い値を採るため（前提 A1） |

### 10.2 ビジネスリスク
該当なし。

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: FR1 に挙げた各経路で、循環する別名、待機リストを膨らませる幅の広い別名、マージキーの爆発を含む YAML は、時間上限とメモリ上限の中で、その経路の既存の失敗コードで拒否される。何も書かれない
- [ ] AC-2: 共通の上限値（8 MiB、深さ 64、ノード 100,000）とマージキーの拒否は、3 スクリプトで 1 つの定義から来ている。3 スクリプトに同じ入力を流すと、受け付けるか拒否するかが一致する
- [ ] AC-3: 各上限は境界ちょうどで受け付け、1 つ超えると拒否する（バイト数・深さ・ノード数）
- [ ] AC-4: tier.py record: 日本語を含む決定で、文字数が RECORD_MAX_CHARACTERS 以内のものは書かれ、続けて record を実行すると record-invalid にならずに同じ記録が返る。読み込み時の上限を超える決定は decision-invalid になり、何も書かれない
- [ ] AC-5: マージキーを含む workflow.yaml は、upgrade と upgrade-complete のどちらでも workflow-unreadable になる。マージキーを含まない workflow.yaml は、どちらでも成功する
- [ ] AC-6: verify-record.py は、部分構造を深く共有した workflow.yaml を、時間上限の中で拒否するか処理し終える（指数的な比較が起きない）
- [ ] AC-7: 変更した 4 つのテストモジュールが通る（tests.test_tier_decide_record、tests.test_tier_upgrade、tests.test_collect_retrospect、tests.test_verify_record）。`python3 -m unittest discover -s tests` も通る

### 11.2 KPI
該当なし。

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 異常系（TS-1）: `loop: &a [*a, *a, ...]`（同じ要素を何千個も並べる）や、多段で幅の広い別名を、各経路（tier.yaml / workflow.yaml / roundN.yaml）に置く。経路ごとの失敗コードが、時間上限 20 秒・アドレス空間 2 GiB の中で出ることを確かめる
- [ ] 異常系（TS-2）: 入れ子の `<<: [*m, *m]` の連鎖、明示的な `!!merge` タグ、単純なマージキー 1 個を置き、どの経路でも構築前に拒否されることを確かめる。引用符付きの `'<<'` キーは受け付ける
- [ ] 境界値（TS-3）: 8 MiB ちょうどとその +1、深さ 64 と 65、ノード 100,000 と 100,001 で、受け付けと拒否を確かめる。各スクリプトの経路を通して確かめ、3 スクリプトが同じ定義を使っていることも確かめる
- [ ] 正常系・異常系（TS-4）: 日本語の pre_survey_estimate（文字数は上限内だが、UTF-8 では 1 MiB を超える）を記録してから、record で読み戻す。上限を超える決定（ノード数・深さ・文字数）は decision-invalid になり、ファイルが作られないことを確かめる
- [ ] 正常系・異常系（TS-5）: 同じマージキー付き workflow.yaml で、upgrade / upgrade-complete の両サブコマンドが workflow-unreadable になる。同じ正当な workflow.yaml では両方成功する
- [ ] パフォーマンス（TS-6）: ファンアウト 2 の別名を多段にした workflow.yaml で、verify-record.py の update と `--cap-status` の両方が時間上限の中で workflow-invalid を返し、ファイルが元のバイト列のまま残る。書き込み前の再読み込みが上限外になる場合は edit-failed になる
- [ ] 回帰（TS-7）: 上限内に収まる既存の共有別名のケース（collect-retrospect のコピーされる別名、tier の ac5 共有値、verify-record の別名への参照の拒否）が、これまでどおり動く

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 共通読み込み処理 | FR1 の全経路が通る、上限値とマージキーの扱いを 1 か所で定義した YAML 読み込み処理 |
| ノード | マッピング・シーケンス・スカラー。マッピングのキーも含む |
| 深さ | コンテナの入れ子の段数。ルートのコンテナが 1 段目 |
| マージキー | 平文の `<<` キー、または `!!merge` タグ（タグが `tag:yaml.org,2002:merge`） |
| 再帰する別名 | 自分自身を現在の経路上に含むコンテナ |

## 14. 確認事項

### 14.1 確認済み事項
ユーザーとの対話で確認した事項はない。

### 14.2 未確認・保留事項（前提）
- [ ] A1: 共通の上限値には、今のコードにある最も緩い値を採る: 8 MiB（collect-retrospect の MAX_INPUT_BYTES）、ノード 100,000（tier.py `_load_yaml_document` の max_nodes と collect-retrospect の MAX_COPY_NODES）、深さ 64（MAX_COPY_DEPTH）。これで今受け付けているどのファイルも拒否されない。tier.yaml の読み込み上限は 1 MiB から 8 MiB に上がる
- [ ] A2: マージキーは、3 スクリプトのどの経路でも拒否する（tier.py の upgrade-complete / record の今の動きを全体に広げる）。em-workflow のどの書き手もマージキーを出力しない
- [ ] A3: 再帰する別名は、どの経路でも拒否する（tier.py の record と collect-retrospect の今の動きと同じ）
- [ ] A4: tier.py record で保存前検査に失敗したら、既存のコード decision-invalid（フィールド名なし）で報告する。新しい失敗コードは足さない
- [ ] A5: 共通の読み込み処理は、em-workflow/scripts 配下の 1 つの定義として実装し、3 スクリプトはファイルパスからそれを読み込む。読み込めないときは、その経路の読み込み失敗コードで失敗する（fail closed）。具体的な形は計画で決める
- [ ] A6: スコープは feature-docs の YAML を読む 3 スクリプトの経路だけ。tier.py `_load_rules`（プラグイン自身のルール表）、decision JSON の読み込み、next-action.py は変えない
- [ ] A7: プラグインの version は変えない（main への push 時に Actions が patch を上げる）

## 15. 参考資料

- SPEC.md（同じディレクトリ）
