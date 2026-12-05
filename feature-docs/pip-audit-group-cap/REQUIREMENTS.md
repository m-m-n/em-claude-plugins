---
title: "pip-audit-group-cap"
created_date: 2026-12-05
status: draft
---

# pip-audit-group-cap - 要件定義書

## 1. 概要

### 1.1 背景
変更された pip の lockfile や manifest が同じ名前の版を多数並べていると、版のグループごとに pip-audit が起動されるため、無人レビューが長時間止まる。

### 1.2 目的
- 変更された pip の lockfile や manifest が同じ名前の版を多数並べることで、無人レビューが長時間止まらないようにする。
- pip ユニットごとの pip-audit の起動回数と、同時に存在する一時ファイルの数に、固定の上限を設ける。

### 1.3 スコープ
- `em-workflow/scripts/scan-dependencies.py` の pip ユニットの監査（lockfile 経路と manifest 経路の両方）。
- 上記の変更に合わせた既存テスト `tests/test_sca_pip_lockfile_audit.py`、`tests/test_sca_pip_manifest_prepared_audit.py` の更新と追加。
- デザインステップは行わない。

## 2. ビジネス要件

### 2.1 ビジネス目標
- 変更された pip の lockfile や manifest が同じ名前の版を多数並べることで、無人レビューが長時間止まらないようにする。
- pip ユニットごとの pip-audit の起動回数と、同時に存在する一時ファイルの数に、固定の上限を設ける。

### 2.2 対象ユーザー
| ユーザータイプ | 説明 |
|----------------|------|
| 無人レビューの利用者 | `scan-dependencies.py` による依存関係スキャンを含むレビューを無人で走らせる |

### 2.3 期待される効果
- pip ユニット 1 つあたりの最悪所要時間が 4 x SCAN_TIMEOUT_SECONDS（300 秒）= 20 分に収まる。
- 同時に存在する準備ファイルは常に 1 つ以下になる。

## 3. ユースケース

### 3.1 ユースケース一覧
| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | pip ユニットを監査する | 依存関係スキャン（`run_scan`） | 高 |

### 3.2 ユースケース詳細

#### UC01: pip ユニットを監査する

**アクター**: 依存関係スキャン（`run_scan`）

**事前条件**:
- 変更された pip ユニット（poetry.lock / Pipfile.lock、または requirements.txt / pyproject.toml）がある。

**基本フロー**:
1. 既存の検査（lockfile 経路は変換・宣言ファイル・TOML パーサー、manifest 経路は TOML パーサー・pin 化）を行う。
2. 版のグループ数が上限（4）以下であることを確かめる。
3. グループ k の準備ファイルを作り、pip-audit を起動し、起動が終わったら準備ファイルを消す。これをグループ順に繰り返す。

**代替フロー**:
- 既存の検査のいずれかで失敗した場合、その理由だけを報告し、上限の検査は行わない。
- グループ数が 4 を超える場合、pip-audit を起動せず、準備ファイルも作らず、理由 `pip_version_groups_exceeded` を加えて未完了とする。
- 準備ファイルの作成中または起動中に例外が出た場合、それまでに作った準備ファイルを消して例外をそのまま送出する。

**事後条件**:
- 準備ファイルは 1 つも残っていない。

## 4. 機能要件

### 4.1 機能一覧
| ID | 機能名 | 説明 | 優先度 |
|----|--------|------|--------|
| FR1 | グループ数の固定上限 | pip ユニットごとの版グループ数（pip-audit の起動回数）の上限を 4 とする | 高 |
| FR2 | 上限超過時の理由 | 上限を超えたユニットは理由 `pip_version_groups_exceeded` を加えて未完了とする | 高 |
| FR3 | 上限の適用範囲 | 共通の `_audit_prepared_groups` で検査し、lockfile 経路と manifest 経路の両方に適用する | 高 |
| FR4 | 上限検査の順序 | 既存の検査の後、起動の前に上限を検査する | 高 |
| FR5 | グループごとの一時ファイル | 準備ファイルを起動の直前に作り、起動の終了時に消す | 高 |
| FR6 | 上限以下での挙動 | グループ数 4 以下では現状の挙動を保つ | 高 |
| FR7 | lockfile の excluded 注記 | lockfile 経路で上限を超えた場合、excluded は 0 のままで注記は出ない | 中 |

### 4.2 機能詳細

#### FR1: グループ数の固定上限

**説明**: pip ユニットごとの版グループ数（pip-audit の起動回数）の上限は、`em-workflow/scripts/scan-dependencies.py` のモジュールレベル定数で、値は 4 とする。グループ数が 4 を超えるユニットは pip-audit を起動せず、準備ファイルも作らない。グループ数が 4 以下のユニットは現状どおり監査する。

**ビジネスルール**:
- 上限を超えたときだけスキップする。ちょうど 4 グループなら 4 回起動する。

#### FR2: 上限超過時の理由

**説明**: 上限を超えたユニットは固定トークン `pip_version_groups_exceeded` を理由に加え、完了しない。`run_scan` は `skipped=true` を返し、`skip_reason` にこのトークンを含める。トークンは他の理由と同様に、整列・重複除去のうえ `+` で連結する。

**ビジネスルール**:
- トークンと summary には、グループ数・パッケージ名・パスを含めない。

#### FR3: 上限の適用範囲

**説明**: 上限の検査は共通の `_audit_prepared_groups` に置き、poetry.lock / Pipfile.lock の経路（`_scan_pip_lockfile`）と requirements.txt / pyproject.toml の経路（`_scan_pip_manifest`）の両方に適用する。

**ビジネスルール**:
- manifest 経路で項目を除外したユニットは、上限を超えた場合でも、現状どおり `pip_manifest_entries_unpinnable` を受け取る。

#### FR4: 上限検査の順序

**説明**: lockfile 経路では、上限の検査は既存の変換（`pip_lockfile_unconvertible`）、宣言ファイル（`pip_direct_manifest_not_found`）、TOML パーサー（`pip_toml_parser_unavailable`）の検査の後、起動の前に行う。manifest 経路では、既存の `pip_toml_parser_unavailable` と `pip_manifest_unpinnable` の検査の後に行う。

**ビジネスルール**:
- 既存の検査のいずれかで失敗した場合、その理由だけを報告し、`pip_version_groups_exceeded` は報告しない。
- tomllib が使えない場合、poetry.lock の変換自体に TOML が要るため変換の検査が先に失敗し、上限を超えた poetry.lock は `pip_lockfile_unconvertible` だけを報告する。

#### FR5: グループごとの一時ファイル

**説明**: グループ k の準備ファイルは、その起動の直前に作り、その起動が終わったときに、グループ k+1 のファイルを作る前に消す。準備ファイルは常に 1 つ以下しか存在しない。

**ビジネスルール**:
- 作成中または起動中に例外が出た場合、それまでに作ったファイルを消し、例外はそのまま送出する。
- 所有者のみのパーミッション、システムの一時ディレクトリへの作成、推測できない名前は現状どおりとする。

#### FR6: 上限以下での挙動

**説明**: グループ数が 4 以下の場合、次を現状どおりとする。

- 起動回数と起動順
- 各準備ファイルの内容
- findings の順序と file フィールド
- 理由の重複除去
- 完了しない起動があっても他の起動は続ける
- 準備ファイルのパスを結果に含めない

#### FR7: lockfile の excluded 注記

**説明**: lockfile 経路で上限を超えた場合は起動しないため、excluded は 0 のままで、`pip_lockfile_entries_unpinnable` の注記は出ない（既存の D3）。

**エラーケース**:
| エラー | 条件 | 対応 |
|--------|------|------|
| グループ数超過 | 1 ユニットのグループ数が 4 を超える | 起動せず、`pip_version_groups_exceeded` を理由に加えて未完了とする |
| 作成中・起動中の例外 | 準備ファイルの作成または起動で例外が出る | 作成済みの準備ファイルを消し、例外をそのまま送出する |

## 5. 非機能要件

### 5.1 パフォーマンス要件
- pip ユニット 1 つあたりの最悪所要時間は 4 x SCAN_TIMEOUT_SECONDS（300 秒）= 20 分で上限を持つ（NFR3）。
- 上限の検査では、追加のファイル読み込み、ネットワーク利用、追加のプロセス起動を行わない（NFR2）。

### 5.2 セキュリティ要件
- 入力検証: 信頼できない内容に対して例外を出さない。同じ入力からはバイト単位で同一の結果を返す（NFR1）。
- データ保護: 信頼できないファイル由来のテキスト（名前・版・パス）とグループ数を `skip_reason` と summary に含めない（NFR4）。

### 5.3 可用性要件
該当なし

### 5.4 保守性要件
- ドキュメント: `_scan_pip_lockfile`、`_scan_pip_manifest`、`run_scan` の docstring を上限に合わせて更新する。

### 5.5 互換性要件
- グループ数 4 以下の挙動は現状どおり（FR6）。

## 6. UI/UX要件

該当なし（CLI スクリプト内部の変更で、UI や視覚的な出力はない）

## 7. データ要件

該当なし

## 8. 外部連携

### 8.1 連携システム
| システム名 | 連携方法 | データ |
|------------|----------|--------|
| pip-audit | グループごとにプロセスとして起動 | グループごとの準備ファイル |

### 8.2 API仕様要件
該当なし

## 9. 制約条件

### 9.1 技術的制約
- 上限はモジュールレベル定数とする。
- `prepared_requirements_files` は、全ファイルを先に作る契約から、グループごとに作って消す契約に変わる。シグネチャは変わってよい。

### 9.2 ビジネス上の制約
該当なし

### 9.3 スケジュール制約
該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/pip-audit-group-cap/**`
- `test-docs/pip-audit-group-cap/**`

`feature-docs/pip-audit-group-cap/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/pip-audit-group-cap/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/pip-audit-group-cap/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題
| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| 全準備ファイルの先行作成を固定している既存テストの更新が要る | 中 | `tests/test_sca_pip_lockfile_audit.py`（2 つのパスが一度に渡されること、スコープ内に 2 ファイルが存在すること、2 つ目の mkstemp 失敗時にスコープに入らないこと）と `tests/test_sca_pip_manifest_prepared_audit.py`（起動失敗時に両方の準備ファイルが存在すること）の検証を、グループごとの作成に合わせて更新する |

### 10.2 ビジネスリスク
該当なし

## 11. 成功基準

### 11.1 受け入れ基準
- [ ] AC-1: 1 つの名前を 5 つの版で持つ poetry.lock（有効な pyproject.toml あり）で、pip-audit の起動は 0 回、`skipped=true`、`skip_reason` に `pip_version_groups_exceeded` を含み、一時ディレクトリは空のまま（準備ファイルは一度も作られない）。
- [ ] AC-2: 1 つの名前をちょうど 4 つの版で持つ poetry.lock で、pip-audit をグループ順に 4 回起動し、`skip_reason` に `pip_version_groups_exceeded` が現れない。
- [ ] AC-3: 1 つの名前を 5 つの版で持つ requirements.txt（`-r` によるインクルードを使う）で、起動は 0 回、`skip_reason` に `pip_version_groups_exceeded` を含む。
- [ ] AC-4: 1 つの名前を 5 つの版で持ち、pin でない行も持つ requirements.txt で、`skip_reason` は `pip_manifest_entries_unpinnable+pip_version_groups_exceeded`、起動は 0 回。
- [ ] AC-5: 上限を超え、宣言ファイルが無い poetry.lock では `pip_direct_manifest_not_found` だけを報告し、`pip_version_groups_exceeded` は報告しない。上限を超え、有効な pyproject.toml があり、tomllib が使えない poetry.lock では `pip_lockfile_unconvertible` だけを報告し、`pip_version_groups_exceeded` は報告しない。どちらも起動しない。
- [ ] AC-6: グループが 2 つ以上のスキャンで、各起動の時点で一時ディレクトリに準備ファイルがちょうど 1 つ存在し、スキャン後は 1 つも残らない。
- [ ] AC-7: 起動処理が例外を出した場合、例外は送出され、一時ディレクトリに準備ファイルは残らない。2 つ目のグループのファイル作成に失敗した場合、1 つ目のグループのファイルは消えており、何も残らない。
- [ ] AC-8: 上限超過の結果で、`skip_reason` と summary に lockfile や manifest 由来のパッケージ名・版・パス・グループ数が含まれない。
- [ ] AC-9: lockfile 経路で、excluded の項目を持つ上限超過の lockfile では、summary に `pip_lockfile_entries_unpinnable` の注記が出ない。
- [ ] AC-10: `python3 -m unittest discover -s tests` が、グループごとの作成に合わせて更新した既存テストを含めて通る。

### 11.2 KPI
該当なし

## 12. テストシナリオ

### 12.1 テスト観点
- [ ] 正常系: 1 つの名前をちょうど 4 つの版で持つ lockfile を 4 回起動で監査する（AC-2）。
- [ ] 異常系: 準備ファイルの作成中・起動中の例外で準備ファイルが残らない（AC-7）。既存の検査の失敗時は既存の理由だけを報告する（AC-5）。
- [ ] 境界値: 4 グループは監査し、5 グループは起動しない（AC-1、AC-2、AC-3、AC-4）。
- [ ] セキュリティ: `skip_reason` と summary に信頼できないファイル由来のテキストとグループ数が含まれない（AC-8）。
- [ ] パフォーマンス: 各起動の時点で準備ファイルが 1 つだけ存在する（AC-6）。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| pip ユニット | 監査の単位となる pip の lockfile（poetry.lock / Pipfile.lock）または manifest（requirements.txt / pyproject.toml） |
| 版グループ | pip ユニット内の pin をまとめた単位。1 グループにつき pip-audit を 1 回起動する |
| 準備ファイル | グループごとに作り、pip-audit の起動に渡す一時ファイル |
| lockfile 経路 | poetry.lock / Pipfile.lock を監査する `_scan_pip_lockfile` |
| manifest 経路 | requirements.txt / pyproject.toml を監査する `_scan_pip_manifest` |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A1: グループ数 4 以下では、起動順、準備ファイルの内容、findings の順序、理由の重複除去、所有者のみのパーミッション、システムの一時ディレクトリへの作成、パスを結果に含めないことは、すべて現状どおりとする。
- [x] A2: グループ数が 4 を超えたときだけスキップする。ちょうど 4 グループなら 4 回起動する。
- [x] A3: グループ数の上限は 4 とする。
- [x] A4: 上限超過時のスキップ理由は `pip_version_groups_exceeded` とする。
- [x] A5: 上限は lockfile 経路と manifest 経路の両方に適用し、共通の `_audit_prepared_groups` で検査する。manifest 経路の `pip_manifest_entries_unpinnable` の挙動は現状どおりとする。
- [x] A6: lockfile 経路では、上限の検査は既存の変換・宣言ファイル・TOML パーサーの検査の後に行う。
- [x] A7: デザインステップは行わない。
- [x] A8: tomllib が使えない場合、上限を超えた poetry.lock は `pip_lockfile_unconvertible` だけを報告する（既存の変換の検査が先に失敗する）。このために `scan-dependencies.py` のコードは変えない。

### 14.2 未確認・保留事項
なし

## 15. 参考資料

- `feature-docs/pip-audit-group-cap/SPEC.md`: 実装仕様
